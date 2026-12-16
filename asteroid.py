import math
import random
import pygame
from circleshape import CircleShape
from constants import (
    ASTEROID_MIN_RADIUS,
    COLOR_AMBER,
    COLOR_CORAL,
    COLOR_CYAN,
    COLOR_HULL,
    COLOR_STAGGER,
)


class Asteroid(CircleShape):
    """Procedural vector polygon asteroid with Rocky, Volatile Coral, and Armored ACS variants."""

    def __init__(self, x: float, y: float, radius: float, variant: str = "rocky") -> None:
        super().__init__(x, y, radius)
        self.variant = variant
        self.angle = random.uniform(0.0, 360.0)
        self.spin_speed = random.uniform(-75.0, 75.0)
        self.flash_timer = 0.0

        size_tier = max(1, round(radius / ASTEROID_MIN_RADIUS))
        if variant == "armored":
            self.max_hp = size_tier * 2 + 1
            self.max_impact = 26.0 * size_tier
            self.color = COLOR_AMBER
            self.points_value = 90 * size_tier
        elif variant == "coral":
            self.max_hp = size_tier
            self.max_impact = 18.0 * size_tier
            self.color = COLOR_CORAL
            self.points_value = 75 * size_tier
        else:
            self.max_hp = 1 if size_tier == 1 else size_tier
            self.max_impact = 20.0 * size_tier
            self.color = COLOR_HULL
            self.points_value = 40 * size_tier

        self.hp = self.max_hp
        self.impact = 0.0
        self.stagger_timer = 0.0
        self.local_shape = self._build_polygon(radius, variant)

    @staticmethod
    def _build_polygon(radius: float, variant: str) -> list[pygame.Vector2]:
        vertex_count = 7 if variant == "coral" else (8 if variant == "armored" else 9)
        pts: list[pygame.Vector2] = []
        for i in range(vertex_count):
            ang = (i / vertex_count) * math.tau + random.uniform(-0.14, 0.14)
            if variant == "armored":
                jitter = random.uniform(0.86, 1.06)
            elif variant == "coral":
                jitter = 1.18 if i % 2 == 0 else 0.72
            else:
                jitter = random.uniform(0.72, 1.12)
            pts.append(pygame.Vector2(math.cos(ang), math.sin(ang)) * (radius * jitter))
        return pts

    @property
    def is_staggered(self) -> bool:
        return self.stagger_timer > 0.0

    def take_hit(self, damage: int, impact: float) -> tuple[bool, bool, bool]:
        """Apply damage and ACS impact. Returns (destroyed, newly_staggered, was_direct_hit)."""
        self.flash_timer = 0.08
        newly_staggered = False
        direct_hit = self.is_staggered

        if direct_hit:
            actual_damage = damage * 2
        else:
            actual_damage = damage
            if self.variant == "armored":
                self.impact += impact
                if self.impact >= self.max_impact:
                    self.impact = self.max_impact
                    self.stagger_timer = 3.0
                    newly_staggered = True

        self.hp -= actual_damage
        if self.hp <= 0:
            return True, newly_staggered, direct_hit
        return False, newly_staggered, direct_hit

    def update(self, dt: float) -> None:
        self.position += self.velocity * dt
        self.wrap_position()
        self.angle += self.spin_speed * dt
        if self.flash_timer > 0:
            self.flash_timer = max(0.0, self.flash_timer - dt)
        if self.stagger_timer > 0:
            self.stagger_timer = max(0.0, self.stagger_timer - dt)
            if self.stagger_timer == 0:
                self.impact = 0.0
        elif self.impact > 0:
            self.impact = max(0.0, self.impact - 4.0 * dt)

    def split(self) -> list["Asteroid"]:
        self.kill()
        if self.radius <= ASTEROID_MIN_RADIUS:
            return []
        angle = random.uniform(22.0, 48.0)
        new_radius = self.radius - ASTEROID_MIN_RADIUS
        children: list[Asteroid] = []
        for sign in (1, -1):
            child = Asteroid(self.position.x, self.position.y, new_radius, variant=self.variant)
            child.velocity = self.velocity.rotate(angle * sign) * 1.22
            children.append(child)
        return children

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = offset
        center = pygame.Vector2(self.position.x + ox, self.position.y + oy)
        pts = [center + p.rotate(self.angle) for p in self.local_shape]

        if self.flash_timer > 0:
            col = COLOR_HULL
        elif self.is_staggered:
            col = COLOR_STAGGER if int(self.stagger_timer * 14) % 2 == 0 else COLOR_CORAL
        else:
            col = self.color

        pygame.draw.polygon(screen, col, pts, width=2)

        if self.variant == "coral":
            inner = [center + (p * 0.45).rotate(-self.angle * 0.6) for p in self.local_shape]
            pygame.draw.polygon(screen, COLOR_CYAN, inner, width=1)
        elif self.variant == "armored":
            inner = [center + (p * 0.58).rotate(self.angle) for p in self.local_shape]
            pygame.draw.polygon(screen, COLOR_STAGGER if self.is_staggered else (160, 110, 50), inner, width=1)
            if self.hp < self.max_hp or self.impact > 0:
                bar_w = int(self.radius * 1.6)
                bx = int(center.x - bar_w // 2)
                by = int(center.y - self.radius - 10)
                pygame.draw.rect(screen, (36, 40, 52), (bx, by, bar_w, 4))
                ratio = max(0.0, min(1.0, self.impact / self.max_impact))
                pygame.draw.rect(screen, COLOR_STAGGER, (bx, by, int(bar_w * ratio), 4))
