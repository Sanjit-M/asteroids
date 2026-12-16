import math
import random
import pygame
from circleshape import CircleShape
from constants import (
    COLOR_AMBER,
    COLOR_CORAL,
    COLOR_CYAN,
    COLOR_HULL,
    ENEMY_SHOT_LIFETIME,
    MISSILE_DAMAGE,
    MISSILE_IMPACT,
    MISSILE_LIFETIME,
    MISSILE_RADIUS,
    MISSILE_SPEED,
    MISSILE_TURN_RATE,
    SHOT_LIFETIME,
    SHOT_RADIUS,
)
from effects import Particle


class Shot(CircleShape):
    """Elongated plasma bolt for RAVEN-01, Wingman, or Galaga/Carrier hostiles."""

    def __init__(
        self,
        x: float,
        y: float,
        velocity: pygame.Vector2 | None = None,
        from_enemy: bool = False,
        damage: int = 1,
        impact: float = 14.0,
        color: tuple[int, int, int] | None = None,
    ) -> None:
        super().__init__(x, y, SHOT_RADIUS)
        if velocity is not None:
            self.velocity = pygame.Vector2(velocity)
        self.from_enemy = from_enemy
        self.damage = damage
        self.impact = impact
        self.color = color or (COLOR_CORAL if from_enemy else COLOR_CYAN)
        self.lifetime = ENEMY_SHOT_LIFETIME if from_enemy else SHOT_LIFETIME

    def update(self, dt: float) -> None:
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.kill()
            return
        self.position += self.velocity * dt
        if self.is_offscreen(margin=60):
            self.kill()

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = offset
        pos = pygame.Vector2(self.position.x + ox, self.position.y + oy)
        direction = self.velocity.normalize() if self.velocity.length_squared() > 0 else pygame.Vector2(0, -1)
        tail = pos - direction * 11
        tip = pos + direction * 5
        pygame.draw.line(screen, self.color, tail, tip, 4)
        pygame.draw.line(screen, COLOR_HULL, pos - direction * 4, tip, 2)


class HomingMissile(CircleShape):
    """Armored Core FCS shoulder-pod missile with curving Itano-Circus guidance."""

    def __init__(
        self,
        x: float,
        y: float,
        initial_angle_deg: float,
        target: CircleShape | None = None,
        trail_particles: list[Particle] | None = None,
    ) -> None:
        super().__init__(x, y, MISSILE_RADIUS)
        self.angle = initial_angle_deg
        self.speed = MISSILE_SPEED
        self.velocity = pygame.Vector2(0, 1).rotate(self.angle) * (self.speed * 0.72)
        self.target = target
        self.lifetime = MISSILE_LIFETIME
        self.damage = MISSILE_DAMAGE
        self.impact = MISSILE_IMPACT
        self.arm_delay = 0.09
        self._trail = trail_particles
        self._trail_timer = 0.0

    def update(self, dt: float) -> None:
        self.lifetime -= dt
        if self.lifetime <= 0:
            self.kill()
            return

        self.arm_delay = max(0.0, self.arm_delay - dt)
        if self.target is not None and not self.target.alive():
            self.target = None

        if self.arm_delay <= 0 and self.target is not None:
            desired = self.target.position - self.position
            if desired.length_squared() > 1e-4:
                desired_angle = pygame.Vector2(0, 1).angle_to(desired)
                diff = (desired_angle - self.angle + 180.0) % 360.0 - 180.0
                max_turn = MISSILE_TURN_RATE * dt
                self.angle += max(-max_turn, min(max_turn, diff))

        self.speed = min(MISSILE_SPEED * 1.15, self.speed + 140.0 * dt)
        self.velocity = pygame.Vector2(0, 1).rotate(self.angle) * self.speed
        self.position += self.velocity * dt

        if self._trail is not None:
            self._trail_timer += dt
            if self._trail_timer >= 0.025:
                self._trail_timer = 0.0
                col = random.choice([COLOR_CORAL, COLOR_AMBER, COLOR_HULL])
                self._trail.append(
                    Particle(
                        self.position.x,
                        self.position.y,
                        -self.velocity.x * 0.12 + random.uniform(-18, 18),
                        -self.velocity.y * 0.12 + random.uniform(-18, 18),
                        col,
                        lifetime=0.28,
                        radius=2.6,
                        drag=3.0,
                    )
                )

        if self.is_offscreen(margin=120):
            self.kill()

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = offset
        fwd = pygame.Vector2(0, 1).rotate(self.angle)
        side = fwd.rotate(90)
        cx, cy = self.position.x + ox, self.position.y + oy
        center = pygame.Vector2(cx, cy)
        pts = [
            center + fwd * 10,
            center - fwd * 6 + side * 4,
            center - fwd * 3,
            center - fwd * 6 - side * 4,
        ]
        pygame.draw.polygon(screen, COLOR_AMBER, pts, width=2)
        pygame.draw.circle(screen, COLOR_CORAL, (int(cx - fwd.x * 5), int(cy - fwd.y * 5)), 3)
        _ = math.pi
