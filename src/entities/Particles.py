from __future__ import annotations
import math
import random
import pygame


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "color", "gravity")

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        life: float,
        size: float,
        color: tuple[int, int, int],
        gravity: float = 0.0,
    ):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = max(0.001, life)
        self.size = size
        self.color = color
        self.gravity = gravity


class ParticleSystem:
    def __init__(self, max_particles: int = 350):
        self.particles: list[Particle] = []
        self.max_particles = max_particles

    def emit(
        self,
        x: float,
        y: float,
        count: int = 10,
        color: tuple[int, int, int] = (100, 220, 255),
        speed_range: tuple[float, float] = (30.0, 95.0),
        life_range: tuple[float, float] = (0.25, 0.55),
        size_range: tuple[float, float] = (2.0, 4.5),
        gravity: float = 0.0,
        angle_range: tuple[float, float] = (0.0, math.tau),
    ):
        for _ in range(count):
            if len(self.particles) >= self.max_particles:
                self.particles.pop(0)
            ang = random.uniform(angle_range[0], angle_range[1])
            spd = random.uniform(speed_range[0], speed_range[1])
            vx = math.cos(ang) * spd
            vy = math.sin(ang) * spd
            life = random.uniform(life_range[0], life_range[1])
            size = random.uniform(size_range[0], size_range[1])
            self.particles.append(Particle(x, y, vx, vy, life, size, color, gravity))

    def clear(self):
        self.particles.clear()

    def update(self, dt: float = 0.016):
        if not self.particles:
            return
        alive: list[Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0.0:
                continue
            p.vy += p.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.vx *= 0.94
            p.vy *= 0.94
            alive.append(p)
        self.particles = alive

    def render(
        self,
        screen: pygame.Surface,
        offset_x: float = 0.0,
        offset_y: float = 0.0,
        zoom: float = 1.0,
    ):
        if not self.particles:
            return
        sw, sh = screen.get_size()
        for p in self.particles:
            draw_x = int((p.x - offset_x) * zoom)
            draw_y = int((p.y - offset_y) * zoom)
            if draw_x < -16 or draw_x > sw + 16 or draw_y < -16 or draw_y > sh + 16:
                continue
            t = max(0.0, min(1.0, p.life / p.max_life))
            radius = max(1, int(round(p.size * t * zoom)))
            alpha = max(20, min(255, int(235 * t)))
            surf = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*p.color[:3], alpha), (radius + 1, radius + 1), radius)
            screen.blit(surf, (draw_x - radius - 1, draw_y - radius - 1))
