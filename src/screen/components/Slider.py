from __future__ import annotations
import pygame
from screen.components.Widget import Widget


class Slider(Widget):
    def __init__(
        self,
        x: int = 0,
        y: int = 0,
        width: int = 320,
        height: int = 56,
        value: float = 1.0,
        min_val: float = 0.0,
        max_val: float = 1.0,
        label: str = "Громкость",
        onChange=None,
        accent_color: tuple[int, int, int] = (86, 156, 214),
        bg_color: tuple[int, int, int] = (28, 33, 44),
        border_radius: int = 10,
    ):
        super().__init__(x, y, width, height)
        self.min_val = float(min_val)
        self.max_val = float(max_val)
        self.value = max(self.min_val, min(self.max_val, float(value)))
        self.label = label
        self.onChange = onChange
        self.accent_color = accent_color
        self.bg_color = bg_color
        self.border_radius = border_radius
        self.is_dragging = False

    def _get_track_rect(self) -> pygame.Rect:
        return pygame.Rect(self.x + 2, self.y + 2, max(20, self.width - 4), max(10, self.height - 4))

    def _ratio(self) -> float:
        span = self.max_val - self.min_val
        if span <= 0:
            return 0.0
        return max(0.0, min(1.0, (self.value - self.min_val) / span))

    def setValue(self, value: float, notify: bool = False):
        clamped = max(self.min_val, min(self.max_val, float(value)))
        changed = abs(clamped - self.value) > 1e-6
        self.value = clamped
        if notify and changed and self.onChange:
            self.onChange(self.value)

    def _update_from_mouse(self, mouseX: int):
        track = self._get_track_rect()
        t = (mouseX - track.x) / max(1, track.width)
        t = max(0.0, min(1.0, t))
        new_val = self.min_val + t * (self.max_val - self.min_val)
        self.setValue(new_val, notify=True)

    def mouseClicked(self, mouseX: int, mouseY: int, button: int) -> bool:
        if not self.visible or not self.enabled:
            return False
        if button == 1 and self.isHovered(mouseX, mouseY):
            self.is_dragging = True
            self._update_from_mouse(mouseX)
            return True
        return False

    def render(self, screen: pygame.Surface, mouseX: int, mouseY: int):
        if not self.visible:
            return

        if self.is_dragging:
            pressed = pygame.mouse.get_pressed()
            if not pressed[0]:
                self.is_dragging = False
            else:
                cur_mx, _ = pygame.mouse.get_pos()
                self._update_from_mouse(cur_mx)

        hovered = (self.isHovered(mouseX, mouseY) or self.is_dragging) and self.enabled
        rect = self.getRect()

        bg = (34, 40, 54) if hovered else self.bg_color
        border = self.accent_color if hovered else (50, 58, 76)
        pygame.draw.rect(screen, bg, rect, border_radius=self.border_radius)

        track = self._get_track_rect()
        ratio = self._ratio()
        fill_w = int(track.width * ratio)

        if fill_w > 0:
            fill_surf = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
            fill_alpha = 145 if hovered else 110
            fill_col = (*self.accent_color, fill_alpha)
            old_clip = fill_surf.get_clip()
            fill_surf.set_clip(pygame.Rect(2, 2, fill_w, track.height))
            pygame.draw.rect(
                fill_surf,
                fill_col,
                (0, 0, rect.width, rect.height),
                border_radius=self.border_radius,
            )
            fill_surf.set_clip(old_clip)
            screen.blit(fill_surf, (rect.x, rect.y))

            if 0 < fill_w < track.width:
                bar_x = track.x + fill_w
                pygame.draw.line(
                    screen,
                    (225, 238, 255) if hovered else self.accent_color,
                    (bar_x, track.y + 2),
                    (bar_x, track.bottom - 3),
                    3,
                )

        pygame.draw.rect(screen, border, rect, width=2, border_radius=self.border_radius)

        from game.Game import Game
        game = Game.getInstance()
        pct = int(round(ratio * 100))
        if game and game.fontManager:
            txt_surf = game.fontManager.renderText(
                f"{self.label}: {pct}%",
                size=17,
                color=(245, 248, 255),
                font_name="Consolas",
            )
            txt_rect = txt_surf.get_rect(center=rect.center)
            screen.blit(txt_surf, txt_rect)
