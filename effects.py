import math
import random
import pygame
from circleshape import CircleShape
from constants import (
    COLOR_AMBER,
    COLOR_CORAL,
    COLOR_CYAN,
    COLOR_EMERALD,
    COLOR_GRID,
    COLOR_HULL,
    COLOR_STAGGER,
    POWERUP_LIFETIME,
    POWERUP_RADIUS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)


def _blend(color: tuple[int, int, int], alpha: float) -> tuple[int, int, int]:
    a = max(0.0, min(1.0, alpha))
    return (int(color[0] * a), int(color[1] * a), int(color[2] * a))


class Starfield:
    """3-layer parallax starfield with subtle Armored Core tactical grid."""

    def __init__(self, width: int = SCREEN_WIDTH, height: int = SCREEN_HEIGHT) -> None:
        self.width = width
        self.height = height
        self.time = 0.0
        self.stars: list[list[float]] = []
        for _ in range(110):
            layer = random.choice([0.15, 0.35, 0.65])
            self.stars.append([
                random.uniform(0, width),
                random.uniform(0, height),
                layer,
                random.uniform(0.0, math.tau),
                1.0 if layer < 0.4 else 1.8,
            ])

    def update(self, dt: float, player_vel: pygame.Vector2 | None = None) -> None:
        self.time += dt
        vx = (player_vel.x * 0.14) if player_vel is not None else 0.0
        vy = (player_vel.y * 0.14) if player_vel is not None else 0.0
        for s in self.stars:
            layer = s[2]
            s[0] = (s[0] - vx * layer * dt) % self.width
            s[1] = (s[1] + (14.0 * layer - vy * layer) * dt) % self.height

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = offset
        for gx in range(160, self.width, 160):
            pygame.draw.line(screen, COLOR_GRID, (gx + ox, 0), (gx + ox, self.height), 1)
        for gy in range(120, self.height, 120):
            pygame.draw.line(screen, COLOR_GRID, (0, gy + oy), (self.width, gy + oy), 1)

        for sx, sy, layer, phase, size in self.stars:
            twinkle = 0.55 + 0.45 * math.sin(self.time * 2.4 + phase)
            brightness = int((70 + 165 * layer) * twinkle)
            col = (brightness, min(255, brightness + 10), min(255, brightness + 22))
            pygame.draw.circle(screen, col, (int(sx + ox), int(sy + oy)), int(size))


class Particle:
    """Short-lived additive-style spark / exhaust / debris particle."""

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        color: tuple[int, int, int],
        lifetime: float = 0.45,
        radius: float = 2.6,
        drag: float = 2.4,
    ) -> None:
        self.position = pygame.Vector2(x, y)
        self.velocity = pygame.Vector2(vx, vy)
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = max(0.01, lifetime)
        self.radius = radius
        self.drag = drag

    def update(self, dt: float) -> bool:
        self.lifetime -= dt
        if self.lifetime <= 0:
            return False
        self.position += self.velocity * dt
        self.velocity *= max(0.0, 1.0 - self.drag * dt)
        return True

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        alpha = self.lifetime / self.max_lifetime
        r = max(1, int(self.radius * alpha))
        pos = (int(self.position.x + offset[0]), int(self.position.y + offset[1]))
        pygame.draw.circle(screen, _blend(self.color, alpha), pos, r)


class ShockwaveRing:
    """Expanding vector shockwave ring for Coral bursts, Quick Boost, and Boss breaks."""

    def __init__(
        self,
        x: float,
        y: float,
        max_radius: float,
        color: tuple[int, int, int],
        duration: float = 0.4,
        width: int = 3,
    ) -> None:
        self.position = pygame.Vector2(x, y)
        self.max_radius = max_radius
        self.color = color
        self.duration = max(0.05, duration)
        self.elapsed = 0.0
        self.width = width

    def update(self, dt: float) -> bool:
        self.elapsed += dt
        return self.elapsed < self.duration

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        t = min(1.0, self.elapsed / self.duration)
        eased = 1.0 - (1.0 - t) ** 2
        radius = max(4, int(self.max_radius * eased))
        pos = (int(self.position.x + offset[0]), int(self.position.y + offset[1]))
        pygame.draw.circle(screen, _blend(self.color, 1.0 - t), pos, radius, width=self.width)


class Afterimage:
    """Fading wireframe silhouette spawned during Armored Core Quick Boost."""

    def __init__(
        self,
        points: list[pygame.Vector2],
        color: tuple[int, int, int] = COLOR_CYAN,
        lifetime: float = 0.28,
    ) -> None:
        self.points = [pygame.Vector2(p) for p in points]
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = max(0.01, lifetime)

    def update(self, dt: float) -> bool:
        self.lifetime -= dt
        return self.lifetime > 0

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        alpha = self.lifetime / self.max_lifetime
        pts = [(p.x + offset[0], p.y + offset[1]) for p in self.points]
        pygame.draw.polygon(screen, _blend(self.color, alpha * 0.85), pts, width=1)


class FloatingText:
    """Upward-drifting tactical combat callout (+SCORE, DIRECT HIT!, STAGGERED!)."""

    def __init__(
        self,
        x: float,
        y: float,
        text: str,
        color: tuple[int, int, int] = COLOR_STAGGER,
        lifetime: float = 0.9,
        scale: int = 18,
    ) -> None:
        self.position = pygame.Vector2(x, y)
        self.text = text
        self.color = color
        self.lifetime = lifetime
        self.max_lifetime = max(0.01, lifetime)
        self.scale = scale

    def update(self, dt: float) -> bool:
        self.lifetime -= dt
        self.position.y -= 36.0 * dt
        return self.lifetime > 0

    def draw(
        self,
        screen: pygame.Surface,
        font: pygame.font.Font,
        offset: tuple[int, int] = (0, 0),
    ) -> None:
        alpha = self.lifetime / self.max_lifetime
        surf = font.render(self.text, True, _blend(self.color, min(1.0, alpha * 1.2)))
        rect = surf.get_rect(center=(int(self.position.x + offset[0]), int(self.position.y + offset[1])))
        screen.blit(surf, rect)


POWERUP_COLORS = {
    "WINGMAN": COLOR_CYAN,
    "SPREAD": COLOR_AMBER,
    "OVERDRIVE": COLOR_CORAL,
    "REPAIR": COLOR_EMERALD,
}

POWERUP_LABELS = {
    "WINGMAN": "W",
    "SPREAD": "S",
    "OVERDRIVE": "O",
    "REPAIR": "+",
}


class PowerUp(CircleShape):
    """Rotating vector diamond pickup dropped by Coral rocks & Carriers."""

    def __init__(self, x: float, y: float, kind: str | None = None) -> None:
        super().__init__(x, y, POWERUP_RADIUS)
        self.kind = kind or random.choice(["WINGMAN", "SPREAD", "OVERDRIVE", "REPAIR"])
        self.color = POWERUP_COLORS.get(self.kind, COLOR_HULL)
        self.label = POWERUP_LABELS.get(self.kind, "?")
        self.lifetime = POWERUP_LIFETIME
        self.angle = 0.0
        self.velocity = pygame.Vector2(random.uniform(-28, 28), random.uniform(18, 48))

    def update(self, dt: float) -> None:
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.kill()
            return
        self.position += self.velocity * dt
        self.wrap_position()
        self.angle += 110.0 * dt

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        if self.lifetime < 3.0 and int(self.lifetime * 10) % 2 == 0:
            return
        cx = self.position.x + offset[0]
        cy = self.position.y + offset[1]
        pts = []
        for i in range(4):
            a = math.radians(self.angle + i * 90)
            pts.append((cx + math.cos(a) * self.radius, cy + math.sin(a) * self.radius))
        pygame.draw.polygon(screen, self.color, pts, width=2)
        pygame.draw.circle(screen, COLOR_HULL, (int(cx), int(cy)), 3)


def spawn_explosion(
    particles: list[Particle],
    x: float,
    y: float,
    color: tuple[int, int, int],
    count: int = 18,
    speed_range: tuple[float, float] = (60.0, 260.0),
) -> None:
    for _ in range(count):
        ang = random.uniform(0, math.tau)
        spd = random.uniform(*speed_range)
        particles.append(
            Particle(
                x,
                y,
                math.cos(ang) * spd,
                math.sin(ang) * spd,
                color,
                lifetime=random.uniform(0.28, 0.65),
                radius=random.uniform(2.0, 4.2),
            )
        )
