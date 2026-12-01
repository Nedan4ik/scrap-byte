from __future__ import annotations
import math
from pathlib import Path
import pygame
from textures.SpriteSheet import SpriteSheet, AnimatedSprite


class Drone:
    DIR_OFFSETS = [(0, -1), (1, 0), (0, 1), (-1, 0)]

    def __init__(
        self,
        col: int = 9,
        row: int = 9,
        x: float = 0.0,
        y: float = 0.0,
        xml_path: str | Path = "assets/drone.xml",
    ):
        self.col = col
        self.row = row
        self.x = x
        self.y = y

        self.target_col = col
        self.target_row = row
        self.start_x = x
        self.start_y = y
        self.target_x = x
        self.target_y = y

        self.is_moving = False
        self.move_progress = 1.0
        self.move_duration = 0.7
        self.move_speed = 1.0 / self.move_duration

        self.is_turning = False
        self.turn_progress = 1.0
        self.turn_duration = self.move_duration
        self.turn_speed = 1.0 / self.turn_duration
        self.start_angle = 0.0

        self.heading = 0
        self.angle = 0.0
        self.target_angle = 0.0

        self.time = 0.0
        self.is_busy = False
        self.carrying_trash = None
        self.crashed = False
        self.crash_reason: str | None = None
        self.crash_scale: float = 1.0
        self.fall_vx: float = 0.0
        self.fall_vy: float = 0.0

        self.spritesheet = SpriteSheet(xml_path)
        self.sprite = AnimatedSprite(self.spritesheet, default_anim="idle", fps=8.0)

    @staticmethod
    def ease_back_out(t: float) -> float:
        c1 = 1.35
        c3 = c1 + 1.0
        u = math.pow(t, 2.7)
        return 1.0 + c3 * math.pow(u - 1.0, 3) + c1 * math.pow(u - 1.0, 2)

    def idle(self):
        if not self.is_busy and self.sprite.current_anim != "idle":
            self.sprite.play("idle", loop=True, fps=6.0)

    def turn_left(self):
        if self.is_busy or self.crashed:
            return
        self.heading = (self.heading - 1) % 4
        self.start_angle = self.angle
        self.target_angle += 90.0
        self.turn_progress = 0.0
        self.is_turning = True
        from sound.SoundManager import SoundManager
        SoundManager.get_instance().play_drone_turn()

    def turn_right(self):
        if self.is_busy or self.crashed:
            return
        self.heading = (self.heading + 1) % 4
        self.start_angle = self.angle
        self.target_angle -= 90.0
        self.turn_progress = 0.0
        self.is_turning = True
        from sound.SoundManager import SoundManager
        SoundManager.get_instance().play_drone_turn()

    def move_forward(self, level) -> bool:
        if self.is_busy or self.is_moving or self.crashed:
            return False

        dcol, drow = self.DIR_OFFSETS[self.heading]
        nxt_c = self.col + dcol
        nxt_r = self.row + drow

        is_air_tile = level.is_air(nxt_c, nxt_r)
        is_obs_tile = bool(getattr(level, "is_obstacle", lambda c, r: False)(nxt_c, nxt_r))
        if is_air_tile or is_obs_tile:
            from sound.SoundManager import SoundManager
            sm = SoundManager.get_instance()
            self.crashed = True
            if is_air_tile:
                self.crash_reason = "fall"
                self.fall_vx = dcol * 45.0
                self.fall_vy = drow * 45.0
                sm.play_drone_fall()
            else:
                self.crash_reason = "obstacle"
                sm.play_drone_crash()
            if hasattr(level, "particles") and level.particles:
                level.particles.emit(
                    self.x,
                    self.y,
                    count=22 if is_obs_tile else 12,
                    color=(255, 105, 60) if is_obs_tile else (140, 190, 255),
                    speed_range=(45.0, 145.0),
                    life_range=(0.25, 0.55),
                    size_range=(2.5, 5.0),
                )
            return False

        self.start_move(nxt_c, nxt_r, level)
        from sound.SoundManager import SoundManager
        SoundManager.get_instance().play_drone_move()
        return True

    def start_move(self, target_col: int, target_row: int, level):
        self.is_moving = True
        self.target_col = target_col
        self.target_row = target_row
        self.start_x = self.x
        self.start_y = self.y
        tx, ty = level.get_block_center(target_col, target_row)
        self.target_x = tx
        self.target_y = ty
        self.move_progress = 0.0
        self.move_speed = 1.0 / self.move_duration
        self.sprite.play("move_forward", loop=True, fps=12.0)

    def pickup(self, on_complete=None):
        self.is_busy = True

        def _finish():
            self.is_busy = False
            self.idle()
            if on_complete:
                on_complete()

        speed_scale = 0.7 / self.move_duration if self.move_duration > 0 else 1.0
        self.sprite.play("pickup", loop=False, fps=8.0 * speed_scale, on_finish=_finish)

    def update(self, dt: float = 0.016):
        self.time += dt

        if self.crashed:
            if self.crash_reason == "fall":
                self.crash_scale = max(0.05, self.crash_scale - dt * 1.4)
                self.x += self.fall_vx * dt
                self.y += (self.fall_vy + 60.0) * dt
                self.angle += 180.0 * dt
            else:
                self.crash_scale = max(0.0, self.crash_scale - dt * 2.2)
            self.sprite.update(dt)
            return

        if self.is_turning:
            self.turn_speed = 1.0 / self.move_duration
            self.turn_progress += dt * self.turn_speed
            t = min(1.0, self.turn_progress)
            ease = self.ease_back_out(t)
            self.angle = self.start_angle + (self.target_angle - self.start_angle) * ease

            if not self.is_busy and not self.is_moving:
                if self.target_angle > self.start_angle:
                    self.sprite.play("turn_left", loop=False, fps=10.0)
                else:
                    self.sprite.play("turn_right", loop=False, fps=10.0)

            if t >= 1.0:
                self.angle = self.target_angle
                self.is_turning = False
                if not self.is_moving and not self.is_busy:
                    self.idle()

        if self.is_moving:
            if not self.is_busy and self.sprite.current_anim != "move_forward":
                self.sprite.play("move_forward", loop=True, fps=12.0)
            self.move_speed = 1.0 / self.move_duration
            self.move_progress += dt * self.move_speed
            t = min(1.0, self.move_progress)
            ease = self.ease_back_out(t)
            self.x = self.start_x + (self.target_x - self.start_x) * ease
            self.y = self.start_y + (self.target_y - self.start_y) * ease

            if t >= 1.0:
                self.col = self.target_col
                self.row = self.target_row
                self.x = self.target_x
                self.y = self.target_y
                self.is_moving = False
                from sound.SoundManager import SoundManager
                SoundManager.get_instance().stop_drone_move()
                if not self.is_turning and not self.is_busy:
                    self.idle()
        elif not self.is_turning and not self.is_moving and not self.is_busy:
            if self.sprite.current_anim not in ("idle",):
                self.idle()

        self.sprite.update(dt)

    def render(self, screen: pygame.Surface, offset_x: float = 0.0, offset_y: float = 0.0, zoom: float = 1.0):
        hover_damping = 0.2 if self.is_moving else 1.0
        hover_y = math.sin(self.time * 3.2) * 1.6 * hover_damping
        hover_x = math.cos(self.time * 1.8) * 0.8 * hover_damping

        # Screen coordinates for the drone (hovering in air)
        draw_x = int((self.x + hover_x - offset_x) * zoom)
        draw_y = int((self.y + hover_y - offset_y) * zoom)

        sw, sh = screen.get_size()
        margin = int(60 * zoom)
        if draw_x < -margin or draw_x > sw + margin or draw_y < -margin or draw_y > sh + margin:
            return

        # Ground shadow position on the platform tile beneath the hovering drone
        ground_x = int((self.x - offset_x) * zoom)
        ground_y = int((self.y + 14 - offset_y) * zoom)

        # Scale and alpha breathe subtly with hover height (higher drone = slightly softer shadow)
        height_factor = max(0.85, min(1.15, 1.0 - hover_y * 0.05))
        shadow_w = max(8, int(42 * zoom * height_factor))
        shadow_h = max(4, int(20 * zoom * height_factor))
        shadow_alpha = max(60, min(140, int(115 - hover_y * 12)))

        shadow_surf = pygame.Surface((shadow_w, shadow_h), pygame.SRCALPHA)
        # Soft outer diffuse shadow
        pygame.draw.ellipse(shadow_surf, (4, 6, 12, shadow_alpha // 2), (0, 0, shadow_w, shadow_h))
        # Dense inner core shadow under the chassis
        core_w = max(3, int(shadow_w * 0.65))
        core_h = max(2, int(shadow_h * 0.65))
        pygame.draw.ellipse(
            shadow_surf,
            (2, 3, 6, shadow_alpha),
            ((shadow_w - core_w) // 2, (shadow_h - core_h) // 2, core_w, core_h),
        )
        if not (self.crashed and self.crash_reason == "fall"):
            screen.blit(shadow_surf, (ground_x - shadow_w // 2, ground_y - shadow_h // 2))

        # Render the drone sprite itself above the ground shadow
        drone_scale = 1.05 * zoom * self.crash_scale
        if drone_scale > 0.02:
            self.sprite.render(screen, draw_x, draw_y, angle=self.angle, scale=drone_scale)

        if self.carrying_trash is not None:
            cargo_r = max(3, int(6 * zoom))
            cargo_col = getattr(self.carrying_trash, "color", (46, 204, 113))
            cargo_border = getattr(self.carrying_trash, "border_color", (220, 255, 230))
            cx, cy = draw_x, draw_y - int(18 * zoom)
            pygame.draw.circle(screen, (15, 20, 28), (cx, cy), cargo_r + 2)
            pygame.draw.circle(screen, cargo_col, (cx, cy), cargo_r)
            pygame.draw.circle(screen, cargo_border, (cx, cy), cargo_r, width=1)
