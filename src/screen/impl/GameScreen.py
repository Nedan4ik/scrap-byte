from __future__ import annotations
import math
import time
import pygame
from screen.Screen import Screen
from screen.components.Button import Button
from levels.Level import Level
from levels.Trash import Trash
from coding.Interpretator import Interpretator
from coding.Renderer import Renderer
from coding.ExecutionResult import ExecutionResult


class GameScreen(Screen):
    def __init__(self, level_index: int = 1, restart: bool = False, initial_layout: dict | None = None):
        super().__init__()

        self.level_index = level_index
        saved = None
        if self.game and hasattr(self.game, "saveManager") and self.game.saveManager:
            saved = self.game.saveManager.load_level(self.level_index)

        from levels.Levels import Levels
        self.level = Levels.get(self.level_index)
        if initial_layout is not None:
            self.level.load_state(initial_layout)
        self._initial_layout_snapshot: dict = initial_layout if initial_layout is not None else self.level.to_dict()
        from sound.SoundManager import SoundManager
        SoundManager.get_instance().play_ambient()
        self.last_screen_size: tuple[int, int] = (0, 0)
        self._notified_completion: bool = False
        self._was_previously_completed: bool = bool(saved and saved.get("completed", False))
        self._level_completed: bool = False

        if saved and "camera" in saved and not restart:
            cam = saved["camera"]
            if isinstance(cam, dict) and "x" in cam and "y" in cam:
                self.level.camera_x = float(cam["x"])
                self.level.camera_y = float(cam["y"])
                self.level.camera_initialized = True

        self.interpretator = Interpretator(context={"game": self.game, "level": self.level, "drone": self.level.drone}, level_index=self.level_index)
        self._pending_restart_timer: float | None = None
        self._pending_next_level_timer: float | None = None
        self._last_frame_time: float = time.perf_counter()
        self.code_editor = self.addWidget(
            Renderer(
                x=460,
                y=244,
                width=320,
                height=336,
                interpretator=self.interpretator,
                level=self.level,
                on_run=self._handle_run_started,
                on_layout_change=lambda *args: self.save_progress(),
                on_execution_finish=self._handle_execution_finished,
            )
        )

        if saved and "editor" in saved:
            editor_data = {k: v for k, v in saved["editor"].items() if k not in ("tabs", "active_tab")}
            self.code_editor.load_dict(editor_data)

        self.speed_options = [1, 2, 4]
        from game.ConfigManager import ConfigManager
        saved_mult = int(ConfigManager.get_instance().get("gameplay", "speed_multiplier", 1))
        self.speed_index = self.speed_options.index(saved_mult) if saved_mult in self.speed_options else 0
        self.speed_button = self.addWidget(
            Button(
                x=600,
                y=20,
                width=200,
                height=44,
                text="Скорость: 1x",
                onClick=self.cycle_speed,
                font_size=18,
                bg_color=(32, 38, 52),
                hover_color=(48, 58, 78),
                text_color=(220, 230, 245),
                border_radius=10,
            )
        )
        self._apply_speed()

        self.zoom = 1.0
        self.target_zoom = 1.0
        self.min_zoom = 0.4
        self.max_zoom = 2.5

        self.is_dragging = False
        self.drag_button = 0
        self.drag_start_mouse = (0, 0)
        self.drag_start_cam = (0.0, 0.0)
        self.drag_moved = False

        self.is_panning = False
        self.target_camera_x = 0.0
        self.target_camera_y = 0.0

    def mouseScrolled(self, mouseX: int, mouseY: int, scrollY: int):
        if self.code_editor.visible and self.code_editor.isHovered(mouseX, mouseY):
            super().mouseScrolled(mouseX, mouseY, scrollY)
            return

        if scrollY > 0:
            self.target_zoom = min(self.max_zoom, self.target_zoom * 1.15)
        elif scrollY < 0:
            self.target_zoom = max(self.min_zoom, self.target_zoom / 1.15)

    def mouseClicked(self, mouseX: int, mouseY: int, button: int):
        if self.speed_button.visible and self.speed_button.isHovered(mouseX, mouseY):
            super().mouseClicked(mouseX, mouseY, button)
            return

        if self.code_editor.visible and self.code_editor.isHovered(mouseX, mouseY):
            super().mouseClicked(mouseX, mouseY, button)
            return

        if self.code_editor.is_focused:
            self.code_editor.is_focused = False

        if button in (1, 2, 3):
            self.is_dragging = True
            self.is_panning = False
            self.drag_button = button
            self.drag_start_mouse = (mouseX, mouseY)
            self.drag_start_cam = (self.level.camera_x, self.level.camera_y)
            self.drag_moved = False
        super().mouseClicked(mouseX, mouseY, button)

    def mouseReleased(self, mouseX: int, mouseY: int, button: int):
        if self.is_dragging and button == self.drag_button:
            self.is_dragging = False
            if not self.drag_moved:
                w = self.game.window.width if self.game and self.game.window else 800
                h = self.game.window.height if self.game and self.game.window else 600
                self.target_camera_x = self.level.camera_x + (mouseX - w / 2.0) / self.zoom
                self.target_camera_y = self.level.camera_y + (mouseY - h / 2.0) / self.zoom
                self.is_panning = True
        super().mouseReleased(mouseX, mouseY, button)

    def keyPressed(self, keyCode: int):
        if keyCode == pygame.K_F5:
            if self.code_editor:
                self.code_editor.runCode()
            return

        mods = pygame.key.get_mods()
        ctrl_pressed = bool(mods & pygame.KMOD_CTRL)

        if self.code_editor.visible and self.code_editor.is_focused:
            if ctrl_pressed and keyCode == pygame.K_r:
                self.restart_level()
                return

            if keyCode == pygame.K_ESCAPE:
                if getattr(self.code_editor, "autocomplete_items", None):
                    self.code_editor.autocomplete_items = []
                elif self.code_editor.info_open:
                    self.code_editor.info_open = False
                else:
                    self.code_editor.is_focused = False
                return
            super().keyPressed(keyCode)
            return

        if keyCode == pygame.K_r:
            self.restart_level()
            return

        if keyCode == pygame.K_ESCAPE:
            if self.interpretator:
                self.interpretator.stop()
            from sound.SoundManager import SoundManager
            SoundManager.get_instance().stop_low_time_music()
            self.save_progress()
            from screen.impl.MainMenuScreen import MainMenuScreen
            if self.game:
                self.game.openScreen(MainMenuScreen())
            return

        super().keyPressed(keyCode)

    def load_level(self, index: int):
        from levels.Levels import Levels
        self.level_index = max(1, min(Levels.COUNT, index))
        saved = None
        if self.game and hasattr(self.game, "saveManager") and self.game.saveManager:
            saved = self.game.saveManager.load_level(self.level_index)

        self.level = Levels.get(self.level_index)
        self._initial_layout_snapshot = self.level.to_dict()
        self._was_previously_completed = bool(saved and saved.get("completed", False))
        self._level_completed = False
        self.interpretator.set_context(level=self.level, drone=self.level.drone)
        self.interpretator.set_level_restrictions(self.level_index)
        self.code_editor.level = self.level
        if saved and "editor" in saved:
            editor_data = {k: v for k, v in saved["editor"].items() if k not in ("tabs", "active_tab")}
            self.code_editor.load_dict(editor_data)

        self.speed_options = [1, 2, 4]
        from game.ConfigManager import ConfigManager
        saved_mult = int(ConfigManager.get_instance().get("gameplay", "speed_multiplier", 1))
        self.speed_index = self.speed_options.index(saved_mult) if saved_mult in self.speed_options else 0
        self.speed_button = self.addWidget(
            Button(
                x=600,
                y=20,
                width=200,
                height=44,
                text="Скорость: 1x",
                onClick=self.cycle_speed,
                font_size=18,
                bg_color=(32, 38, 52),
                hover_color=(48, 58, 78),
                text_color=(220, 230, 245),
                border_radius=10,
            )
        )
        self._apply_speed()
        for tab in self.code_editor.tabs:
            if tab.title == "Информация о уровне":
                tab.set_text(self.level.get_level_info())
        self.level.camera_initialized = False
        self._notified_completion = False
        self._apply_speed()
        w = self.game.window.width if self.game and self.game.window else 800
        h = self.game.window.height if self.game and self.game.window else 600
        self.level.center_on_drone(w, h, self.zoom)
        self.save_progress()

    def restart_level(self, preserve_layout: bool = False):
        self._pending_restart_timer = None
        self._pending_next_level_timer = None
        if self.interpretator:
            self.interpretator.stop()
        from sound.SoundManager import SoundManager
        sm = SoundManager.get_instance()
        sm.stop_drone_move()
        sm.stop_low_time_music()
        saved_layout = getattr(self, "_initial_layout_snapshot", None) if preserve_layout else None
        self.load_level(self.level_index)
        if saved_layout is not None:
            self.level.load_state(saved_layout)
            self._initial_layout_snapshot = saved_layout
        self.code_editor.set_status("Уровень перезапущен. Попробуй еще раз!", (180, 190, 210))
        if self.game and hasattr(self.game, "openScreen") and getattr(self.game, "window", None) and getattr(self.game.window, "window", None):
            new_screen = GameScreen(level_index=self.level_index, restart=True, initial_layout=saved_layout)
            new_screen.code_editor.show_console = True
            new_screen.code_editor.console_logs = list(self.code_editor.console_logs)
            if hasattr(self, "code_editor") and getattr(self.code_editor, "tabs", None):
                from coding.Renderer import CodeTab
                new_screen.code_editor.tabs = [CodeTab(title=t.title, content=t.getText()) for t in self.code_editor.tabs]
                new_screen.code_editor.active_tab_index = min(self.code_editor.active_tab_index, len(new_screen.code_editor.tabs) - 1)
            new_screen.code_editor.set_status("Уровень перезапущен. Попробуй еще раз!", (180, 190, 210))
            self.game.openScreen(new_screen, use_transition=True)

    def cycle_speed(self):
        self.speed_index = (self.speed_index + 1) % len(self.speed_options)
        from game.ConfigManager import ConfigManager
        ConfigManager.get_instance().set("gameplay", "speed_multiplier", self.speed_options[self.speed_index])
        self._apply_speed()

    def _apply_speed(self):
        mult = self.speed_options[self.speed_index]
        if hasattr(self, "speed_button") and self.speed_button:
            self.speed_button.text = f"Скорость: {mult}x"
        if hasattr(self, "interpretator") and self.interpretator:
            self.interpretator.action_delay = 0.4 / mult
            self.interpretator.check_delay = 0.1 / mult
        if hasattr(self, "level") and self.level and getattr(self.level, "drone", None):
            self.level.drone.move_duration = 0.7 / mult
            self.level.drone.turn_duration = 0.7 / mult

    def _calculate_stars(self, lines_count: int, steps_count: int) -> int:
        par_lines = {1: 8, 2: 16, 3: 18, 4: 24, 5: 32}.get(self.level_index, 24)
        par_steps = {1: 8, 2: 24, 3: 32, 4: 150, 5: 120}.get(self.level_index, 40)
        stars = 1
        if lines_count <= par_lines:
            stars += 1
        if steps_count <= par_steps:
            stars += 1
        return stars

    def next_level(self):
        self._pending_next_level_timer = None
        from levels.Levels import Levels
        if self.level_index >= Levels.COUNT:
            return
        if self.interpretator:
            self.interpretator.stop()
        from sound.SoundManager import SoundManager
        sm = SoundManager.get_instance()
        sm.stop_drone_move()
        sm.stop_low_time_music()
        nxt = self.level_index + 1
        if self.game and hasattr(self.game, "openScreen") and getattr(self.game, "window", None) and getattr(self.game.window, "window", None):
            new_screen = GameScreen(level_index=nxt)
            new_screen.speed_index = self.speed_index
            new_screen._apply_speed()
            self.game.openScreen(new_screen, use_transition=True)
        else:
            self.load_level(nxt)

    def _handle_run_started(self, code: str):
        self._pending_restart_timer = None
        self._pending_next_level_timer = None

    def _handle_execution_finished(self, result: ExecutionResult | None = None):
        if getattr(self.level.drone, "crashed", False):
            reason = getattr(self.level.drone, "crash_reason", None)
            msg = "Дрон упал в пропасть! Перезапуск..." if reason == "fall" else "Дрон разбился о препятствие! Перезапуск..."
            self.code_editor.set_status(msg, (245, 95, 85))
            if self._pending_restart_timer is None:
                self._pending_restart_timer = 0.9
            return

        if getattr(self.level.drone, "crashed", False) and self._pending_restart_timer is None and not self._level_completed:
            if self.interpretator:
                self.interpretator.stop()
            reason = getattr(self.level.drone, "crash_reason", None)
            msg = "Дрон упал в пропасть! Перезапуск..." if reason == "fall" else "Дрон разбился о препятствие! Перезапуск..."
            self.code_editor.set_status(msg, (245, 95, 85))
            self._pending_restart_timer = 0.9

        if (
            getattr(self.level, "time_remaining", None) is not None
            and not self._level_completed
            and self._pending_restart_timer is None
            and self._pending_next_level_timer is None
        ):
            speed_mult = self.speed_options[self.speed_index] if hasattr(self, "speed_options") else 1
            self.level.time_remaining = max(0.0, self.level.time_remaining - real_dt * speed_mult)
            if self.level.time_remaining <= 0.0:
                if self.interpretator:
                    self.interpretator.stop()
                self.code_editor.console_logs.append(("⏱ [Время вышло! Перезапуск уровня...]", (245, 95, 85)))
                self.code_editor.set_status("Время вышло! Перезапуск...", (245, 95, 85))
                self._pending_restart_timer = 0.8

        all_collected = self.level.is_completed()
        if not all_collected:
            if getattr(self.level.drone, "carrying_trash", None) is not None:
                msg = "Груз не сдан в корзину! Отвези его и вызови drop()."
                self.code_editor.console_logs.append((f"⚠ [{msg}]", (245, 160, 60)))
                self.code_editor.set_status(msg, (245, 160, 60))
            else:
                self.code_editor.console_logs.append(("⚠ [Собран не весь мусор. Перезапуск уровня...]", (245, 160, 60)))
                self.code_editor.set_status("Не весь мусор собран. Перезапуск...", (245, 160, 60))
            self._pending_restart_timer = 0.6
        else:
            self._level_completed = True
            code_text = self.code_editor.getActiveCode() if hasattr(self.code_editor, "getActiveCode") else ""
            lines_count = sum(1 for ln in code_text.splitlines() if ln.strip() and not ln.strip().startswith("#"))
            steps_count = getattr(self.interpretator, "steps_count", 0)
            stars = self._calculate_stars(lines_count, steps_count)
            self._last_stars = stars
            self.save_progress()
            from sound.SoundManager import SoundManager
            sm = SoundManager.get_instance()
            sm.stop_low_time_music()
            sm.play_level_win()
            if hasattr(self.level, "particles") and self.level.particles:
                for col in ((78, 225, 190), (241, 196, 15), (86, 180, 255)):
                    self.level.particles.emit(
                        self.level.drone.x,
                        self.level.drone.y,
                        count=14,
                        color=col,
                        speed_range=(60.0, 170.0),
                        life_range=(0.4, 0.85),
                        size_range=(3.0, 5.5),
                    )
            star_str = "★" * stars + "☆" * (3 - stars)
            from levels.Levels import Levels
            if self.level_index < Levels.COUNT:
                self._pending_next_level_timer = 1.5
                self.code_editor.console_logs.append((f"{star_str} [Сектор зачищен! Шагов: {steps_count}, Строк: {lines_count}. Переход через 1.5с...]", (78, 201, 176)))
                self.code_editor.set_status(f"Сектор {self.level_index} зачищен! {star_str} Переход через 1.5с...", (78, 201, 176))
            else:
                self.code_editor.console_logs.append((f"{star_str} [Сектор зачищен! Шагов: {steps_count}, Строк: {lines_count}]", (78, 201, 176)))
                self.code_editor.set_status(f"Сектор {self.level_index} зачищен! {star_str} (Ш:{steps_count} С:{lines_count})", (78, 201, 176))

    def save_progress(self):
        if self.game and hasattr(self.game, "saveManager") and self.game.saveManager:
            data = self.level.to_dict()
            all_collected = self.level.is_completed()
            data["completed"] = all_collected or getattr(self, "_level_completed", False) or getattr(self, "_was_previously_completed", False)
            old_stars = self.game.saveManager.get_level_stars(self.level_index) if hasattr(self.game.saveManager, "get_level_stars") else 0
            cur_stars = getattr(self, "_last_stars", 0)
            best_stars = max(old_stars, cur_stars)
            if best_stars > 0:
                data["stars"] = best_stars
            if hasattr(self, "code_editor") and self.code_editor:
                data["editor"] = {
                    "x": int(self.code_editor.x),
                    "y": int(self.code_editor.y),
                    "w": int(self.code_editor.width),
                    "h": int(self.code_editor.height),
                    "custom_layout": getattr(self.code_editor, "custom_layout", False),
                }
            self.game.saveManager.save(data)
            self.game.saveManager.save_level(self.level_index, data)

    def render(self, screen: pygame.Surface, mouseX: int, mouseY: int):
        now = time.perf_counter()
        real_dt = max(0.001, min(0.1, now - getattr(self, "_last_frame_time", now)))
        self._last_frame_time = now
        dt = 0.016
        w, h = screen.get_size()

        if (w, h) != self.last_screen_size:
            self.last_screen_size = (w, h)
            if not getattr(self.code_editor, "custom_layout", False):
                ed_w = min(420, max(320, int(w * 0.36)))
                ed_h = min(440, max(280, int(h * 0.56)), max(240, h - 100))
                self.code_editor.setPosition(w - ed_w - 20, h - ed_h - 20)
                self.code_editor.setSize(ed_w, ed_h)
            else:
                nx = max(0, min(self.code_editor.x, max(0, w - 80)))
                ny = max(0, min(self.code_editor.y, max(0, h - 80)))
                nw = max(300, min(self.code_editor.width, w))
                nh = max(200, min(self.code_editor.height, h))
                self.code_editor.setPosition(nx, ny)
                self.code_editor.setSize(nw, nh)

        old_zoom = self.zoom
        self.zoom += (self.target_zoom - self.zoom) * min(1.0, 16.0 * dt)
        if abs(self.target_zoom - self.zoom) < 0.001:
            self.zoom = self.target_zoom

        if old_zoom != self.zoom:
            cur_mx, cur_my = pygame.mouse.get_pos()
            world_x = self.level.camera_x + cur_mx / old_zoom
            world_y = self.level.camera_y + cur_my / old_zoom
            self.level.camera_x = world_x - cur_mx / self.zoom
            self.level.camera_y = world_y - cur_my / self.zoom

        if self.is_dragging:
            pressed = pygame.mouse.get_pressed()
            btn_idx = self.drag_button - 1
            if btn_idx < 0 or btn_idx >= len(pressed) or not pressed[btn_idx]:
                self.is_dragging = False
            else:
                cur_mx, cur_my = pygame.mouse.get_pos()
                dx = (cur_mx - self.drag_start_mouse[0]) / self.zoom
                dy = (cur_my - self.drag_start_mouse[1]) / self.zoom
                if abs(cur_mx - self.drag_start_mouse[0]) > 3 or abs(cur_my - self.drag_start_mouse[1]) > 3:
                    self.drag_moved = True
                self.level.camera_x = self.drag_start_cam[0] - dx
                self.level.camera_y = self.drag_start_cam[1] - dy
        elif self.is_panning:
            pan_speed = min(1.0, 12.0 * dt)
            self.level.camera_x += (self.target_camera_x - self.level.camera_x) * pan_speed
            self.level.camera_y += (self.target_camera_y - self.level.camera_y) * pan_speed
            if abs(self.target_camera_x - self.level.camera_x) < 0.5 and abs(self.target_camera_y - self.level.camera_y) < 0.5:
                self.level.camera_x = self.target_camera_x
                self.level.camera_y = self.target_camera_y
                self.is_panning = False

        self.level.update(dt, screen_w=w, screen_h=h, zoom=self.zoom)
        self.level.render(screen, zoom=self.zoom)
        self._render_hovered_cell_coords(screen, mouseX, mouseY)

        if getattr(self.level.drone, "crashed", False) and self._pending_restart_timer is None and not self._level_completed:
            if self.interpretator:
                self.interpretator.stop()
            reason = getattr(self.level.drone, "crash_reason", None)
            msg = "Дрон упал в пропасть! Перезапуск..." if reason == "fall" else "Дрон разбился о препятствие! Перезапуск..."
            self.code_editor.set_status(msg, (245, 95, 85))
            self._pending_restart_timer = 0.9

        if (
            getattr(self.level, "time_remaining", None) is not None
            and not self._level_completed
            and self._pending_restart_timer is None
            and self._pending_next_level_timer is None
        ):
            speed_mult = self.speed_options[self.speed_index] if hasattr(self, "speed_options") else 1
            self.level.time_remaining = max(0.0, self.level.time_remaining - real_dt * speed_mult)
            if self.level.time_remaining <= 0.0:
                if self.interpretator:
                    self.interpretator.stop()
                self.code_editor.console_logs.append(("⏱ [Время вышло! Перезапуск уровня...]", (245, 95, 85)))
                self.code_editor.set_status("Время вышло! Перезапуск...", (245, 95, 85))
                self._pending_restart_timer = 0.8

        all_collected = self.level.is_completed()
        if all_collected and not self._notified_completion:
            self._notified_completion = True
            from levels.Levels import Levels
            nxt = self.level_index + 1 if self.level_index < Levels.COUNT else 1
            self.code_editor.set_status(f"Сектор {self.level_index} зачищен! Следующий: Сектор {nxt}", (78, 201, 176))

        if hasattr(self, "speed_button") and self.speed_button:
            self.speed_button.setPosition(w - self.speed_button.width - 20, 20)

        if self._pending_restart_timer is not None:
            self._pending_restart_timer -= dt
            if self._pending_restart_timer <= 0:
                self._pending_restart_timer = None
                self.restart_level(preserve_layout=True)

        if self._pending_next_level_timer is not None:
            self._pending_next_level_timer -= dt
            if self._pending_next_level_timer <= 0:
                self._pending_next_level_timer = None
                self.next_level()

        super().render(screen, mouseX, mouseY)

        if getattr(self.level, "time_remaining", None) is not None:
            t_limit = getattr(self.level, "time_limit", None) or 1.0
            t_rem = max(0.0, float(self.level.time_remaining))
            ratio = t_rem / t_limit
            urgent = ratio <= 0.20

            if urgent and not self._level_completed:
                from sound.SoundManager import SoundManager
                sm = SoundManager.get_instance()
                if not getattr(sm, "low_time_playing", False):
                    sm.play_time_warning()
                sm.play_low_time_music()
                severity = max(0.0, min(1.0, (0.20 - ratio) / 0.20))
                pulse = 0.65 + 0.35 * math.sin(now * 6.0)
                alpha = int((22 + 58 * severity) * pulse)
                overlay = pygame.Surface((w, h), pygame.SRCALPHA)
                overlay.fill((220, 30, 40, alpha))
                screen.blit(overlay, (0, 0))

            if self.game and getattr(self.game, "fontManager", None):
                rem = max(0, int(math.ceil(t_rem)))
                mins, secs = divmod(rem, 60)
                box_w, box_h = 128, 44
                box_x = w - self.speed_button.width - box_w - 32
                box_y = 20
                rect = pygame.Rect(box_x, box_y, box_w, box_h)
                bg = (52, 26, 32) if urgent else (28, 34, 46)
                border = (235, 85, 85) if urgent else (70, 82, 105)
                txt_col = (255, 130, 120) if urgent else (225, 235, 250)
                pygame.draw.rect(screen, bg, rect, border_radius=10)
                pygame.draw.rect(screen, border, rect, width=2, border_radius=10)
                t_surf = self.game.fontManager.renderText(f"{mins:02d}:{secs:02d}", size=20, color=txt_col, font_name="Consolas")
                screen.blit(t_surf, t_surf.get_rect(center=rect.center))

    def _get_hovered_cell(self, mouseX: int, mouseY: int) -> tuple[int, int] | None:
        if self.level_index < 3 or self.is_dragging:
            return None
        if self.code_editor.visible and self.code_editor.isHovered(mouseX, mouseY):
            return None
        if hasattr(self, "speed_button") and self.speed_button and self.speed_button.visible and self.speed_button.isHovered(mouseX, mouseY):
            return None
        world_x = self.level.camera_x + mouseX / self.zoom
        world_y = self.level.camera_y + mouseY / self.zoom
        col, row = self.level.world_to_grid(world_x, world_y)
        if not (0 <= col < self.level.cols and 0 <= row < self.level.rows):
            return None
        if self.level.is_air(col, row):
            return None
        return col, row

    def _render_hovered_cell_coords(self, screen: pygame.Surface, mouseX: int, mouseY: int):
        hovered = self._get_hovered_cell(mouseX, mouseY)
        if hovered is None:
            return
        col, row = hovered
        w, h = screen.get_size()

        tile_px = max(1, int(math.ceil(self.level.tile_size * self.zoom)))
        draw_x = int((self.level.origin_x + col * self.level.tile_size - self.level.camera_x) * self.zoom)
        draw_y = int((self.level.origin_y + row * self.level.tile_size - self.level.camera_y) * self.zoom)
        depth = max(1, int(round(tile_px * 5.0 / 56.0)))
        top_h = max(1, tile_px - depth)

        blk = self.level.blocks[row][col]
        if getattr(blk, "is_obstacle", False):
            accent = (245, 165, 75)
        elif getattr(blk, "is_gate", False):
            accent = (70, 210, 145) if getattr(blk, "gate_open", False) else (235, 85, 110)
        elif getattr(blk, "is_terminal", False):
            accent = (80, 215, 165) if getattr(blk, "terminal_activated", False) else (86, 185, 255)
        else:
            accent = (96, 200, 255)

        if tile_px >= 4 and top_h >= 4:
            hl = pygame.Surface((tile_px, top_h), pygame.SRCALPHA)
            hl.fill((*accent, 34))
            screen.blit(hl, (draw_x, draw_y))

            arm = max(4, min(11, tile_px // 4))
            x1, y1 = draw_x, draw_y
            x2, y2 = draw_x + tile_px - 1, draw_y + top_h - 1
            for cx, cy, sx, sy in ((x1, y1, 1, 1), (x2, y1, -1, 1), (x1, y2, 1, -1), (x2, y2, -1, -1)):
                pygame.draw.line(screen, accent, (cx, cy), (cx + sx * arm, cy), 2)
                pygame.draw.line(screen, accent, (cx, cy), (cx, cy + sy * arm), 2)

        label = f"({col}, {row})"
        if self.game and getattr(self.game, "fontManager", None):
            txt_surf = self.game.fontManager.renderText(label, size=15, color=(228, 240, 255), font_name="Consolas")
        else:
            font = pygame.font.SysFont("Consolas", 15)
            txt_surf = font.render(label, True, (228, 240, 255))

        pad_x, pad_y = 9, 4
        dot_r = 3
        dot_gap = 6
        pill_w = pad_x * 2 + dot_r * 2 + dot_gap + txt_surf.get_width()
        pill_h = max(24, txt_surf.get_height() + pad_y * 2)

        pill_x = max(8, min(w - pill_w - 8, draw_x + (tile_px - pill_w) // 2))
        pill_y = draw_y - pill_h - 8
        if pill_y < 8:
            pill_y = min(h - pill_h - 8, draw_y + tile_px + 8)

        shadow_surf = pygame.Surface((pill_w, pill_h), pygame.SRCALPHA)
        pygame.draw.rect(shadow_surf, (0, 0, 0, 115), (0, 0, pill_w, pill_h), border_radius=7)
        screen.blit(shadow_surf, (pill_x, pill_y + 2))

        pill_surf = pygame.Surface((pill_w, pill_h), pygame.SRCALPHA)
        pygame.draw.rect(pill_surf, (16, 22, 34, 228), (0, 0, pill_w, pill_h), border_radius=7)
        pygame.draw.rect(pill_surf, (*accent, 210), (0, 0, pill_w, pill_h), width=1, border_radius=7)
        pygame.draw.circle(pill_surf, accent, (pad_x + dot_r, pill_h // 2), dot_r)
        pill_surf.blit(txt_surf, (pad_x + dot_r * 2 + dot_gap, (pill_h - txt_surf.get_height()) // 2))
        screen.blit(pill_surf, (pill_x, pill_y))
