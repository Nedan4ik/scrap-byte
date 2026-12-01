from __future__ import annotations
import pygame


class Block:
    def __init__(
        self,
        isAir: bool = False,
        color: tuple[int, int, int] = (44, 52, 66),
        is_obstacle: bool = False,
        is_gate: bool = False,
        gate_open: bool = False,
        is_terminal: bool = False,
        terminal_activated: bool = False,
    ):
        self.isAir = isAir
        self.color = color
        self.is_obstacle = is_obstacle
        self.is_gate = is_gate
        self.gate_open = gate_open
        self.is_terminal = is_terminal
        self.terminal_activated = terminal_activated
        self.bevel_color = (int(color[0] * 0.52), int(color[1] * 0.52), int(color[2] * 0.52))
        self.shadow_color = (int(color[0] * 0.3), int(color[1] * 0.3), int(color[2] * 0.3))
        self.border_color = (int(color[0] * 0.72), int(color[1] * 0.72), int(color[2] * 0.72))
        self.hi_color = (min(255, color[0] + 28), min(255, color[1] + 28), min(255, color[2] + 28))
        self.inner_color = (int(color[0] * 0.88), int(color[1] * 0.88), int(color[2] * 0.88))

    def render(self, screen: pygame.Surface, draw_x: int, draw_y: int, size: int):
        if self.isAir:
            return

        if self.is_obstacle:
            obs_depth = max(2, int(round(size * 8.0 / 56.0)))
            obs_top_h = max(2, size - obs_depth)
            base_col = (48, 38, 42)
            top_col = (72, 54, 58)
            pygame.draw.rect(screen, top_col, (draw_x, draw_y, size, obs_top_h))
            pygame.draw.rect(screen, base_col, (draw_x, draw_y + obs_top_h, size, obs_depth))
            pygame.draw.rect(screen, (190, 85, 45), (draw_x, draw_y, size, obs_top_h), width=2)
            pygame.draw.line(screen, (225, 140, 50), (draw_x + 3, draw_y + 3), (draw_x + size - 4, draw_y + obs_top_h - 4), 2)
            pygame.draw.line(screen, (225, 140, 50), (draw_x + size - 4, draw_y + 3), (draw_x + 3, draw_y + obs_top_h - 4), 2)
            pygame.draw.rect(screen, (245, 185, 65), (draw_x + size // 2 - 3, draw_y + obs_top_h // 2 - 3, 6, 6))
            return

        depth = max(1, int(round(size * 5.0 / 56.0)))
        top_h = max(1, size - depth)

        pygame.draw.rect(screen, self.color, (draw_x, draw_y, size, top_h))
        pygame.draw.rect(screen, self.bevel_color, (draw_x, draw_y + top_h, size, depth))
        pygame.draw.line(screen, self.shadow_color, (draw_x, draw_y + size - 1), (draw_x + size - 1, draw_y + size - 1))
        pygame.draw.rect(screen, self.border_color, (draw_x, draw_y, size, top_h), width=1)
        pygame.draw.line(screen, self.hi_color, (draw_x + 1, draw_y + 1), (draw_x + size - 2, draw_y + 1))
        pygame.draw.line(screen, self.hi_color, (draw_x + 1, draw_y + 1), (draw_x + 1, draw_y + top_h - 2))

        inset = depth
        if size > inset * 2 and top_h > inset * 2:
            pygame.draw.rect(
                screen,
                self.inner_color,
                (draw_x + inset, draw_y + inset, size - inset * 2, top_h - inset * 2),
                width=1,
            )

        if self.is_gate:
            post_w = max(3, size // 8)
            post_col = (70, 210, 145) if self.gate_open else (235, 65, 95)
            pygame.draw.rect(screen, (30, 34, 44), (draw_x + 2, draw_y + 2, post_w, top_h - 4))
            pygame.draw.rect(screen, (30, 34, 44), (draw_x + size - post_w - 2, draw_y + 2, post_w, top_h - 4))
            pygame.draw.rect(screen, post_col, (draw_x + 2, draw_y + 2, post_w, top_h - 4), width=1)
            pygame.draw.rect(screen, post_col, (draw_x + size - post_w - 2, draw_y + 2, post_w, top_h - 4), width=1)
            if not self.gate_open:
                for frac in (0.3, 0.5, 0.7):
                    ly = draw_y + int(top_h * frac)
                    pygame.draw.line(screen, (255, 60, 100), (draw_x + post_w + 2, ly), (draw_x + size - post_w - 3, ly), 2)
                    pygame.draw.line(screen, (255, 190, 200), (draw_x + post_w + 2, ly), (draw_x + size - post_w - 3, ly), 1)

        if self.is_terminal:
            pad = max(4, size // 5)
            term_rect = pygame.Rect(draw_x + pad, draw_y + pad, max(4, size - pad * 2), max(4, top_h - pad * 2))
            scr_col = (46, 204, 113) if self.terminal_activated else (52, 168, 235)
            border_col = (180, 255, 205) if self.terminal_activated else (160, 225, 255)
            pygame.draw.rect(screen, (20, 26, 36), term_rect, border_radius=4)
            inner_r = term_rect.inflate(-4, -4)
            if inner_r.w > 2 and inner_r.h > 2:
                pygame.draw.rect(screen, scr_col, inner_r, border_radius=2)
            pygame.draw.rect(screen, border_col, term_rect, width=1, border_radius=4)

    def to_dict(self) -> dict:
        return {
            "isAir": self.isAir,
            "color": list(self.color),
            "is_obstacle": self.is_obstacle,
            "is_gate": self.is_gate,
            "gate_open": self.gate_open,
            "is_terminal": self.is_terminal,
            "terminal_activated": self.terminal_activated,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Block:
        return cls(
            isAir=bool(data.get("isAir", False)),
            color=tuple(data.get("color", (44, 52, 66))),
            is_obstacle=bool(data.get("is_obstacle", False)),
            is_gate=bool(data.get("is_gate", False)),
            gate_open=bool(data.get("gate_open", False)),
            is_terminal=bool(data.get("is_terminal", False)),
            terminal_activated=bool(data.get("terminal_activated", False)),
        )
