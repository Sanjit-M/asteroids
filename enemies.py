from collections.abc import Callable
import math
import random
import pygame
from circleshape import CircleShape
from constants import (
    BOSS_BASE_ACS,
    BOSS_BASE_HP,
    BOSS_RADIUS,
    BOSS_STAGGER_DURATION,
    BOSS_TRACTOR_PULL,
    BOSS_TRACTOR_RANGE,
    COLOR_AMBER,
    COLOR_CORAL,
    COLOR_CYAN,
    COLOR_DIM,
    COLOR_EMERALD,
    COLOR_HULL,
    COLOR_STAGGER,
    COLOR_VIOLET,
    ENEMY_DIVE_SPEED,
    ENEMY_ENTER_SPEED,
    ENEMY_SHOT_SPEED,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    VIPER_RADIUS,
    WASP_RADIUS,
)
from shot import Shot


class GalagaFighter(CircleShape):
    """Galaga-style formation interceptor: ENTER -> FORMATION -> DIVE arc."""

    def __init__(
        self,
        x: float,
        y: float,
        slot_pos: pygame.Vector2,
        subtype: str = "wasp",
        wave_scale: float = 1.0,
    ) -> None:
        radius = VIPER_RADIUS if subtype == "viper" else WASP_RADIUS
        super().__init__(x, y, radius)
        self.subtype = subtype
        self.slot_pos = pygame.Vector2(slot_pos)
        self.phase = "ENTER"
        self.age = random.uniform(0.0, math.tau)
        self.angle = 180.0
        self.hp = 2 if subtype == "viper" else 1
        self.points_value = 180 if subtype == "viper" else 110
        self.color = COLOR_CORAL if subtype == "viper" else COLOR_AMBER
        self.fire_timer = random.uniform(1.0, 2.6) / max(0.8, wave_scale)
        self.dive_cooldown = random.uniform(2.5, 6.0)
        self.dive_timer = 0.0
        self.dive_dir = pygame.Vector2(0, 1)
        self.wave_scale = wave_scale
        self.flash_timer = 0.0
        self.dive_fired = False

    def take_hit(self, damage: int) -> bool:
        self.flash_timer = 0.08
        self.hp -= damage
        return self.hp <= 0

    def update_ai(
        self,
        dt: float,
        player_pos: pygame.Vector2,
        spawn_enemy_shot: Callable[[float, float, pygame.Vector2], None],
    ) -> None:
        self.age += dt
        if self.flash_timer > 0:
            self.flash_timer = max(0.0, self.flash_timer - dt)

        sway = pygame.Vector2(math.sin(self.age * 1.6) * 42.0, math.cos(self.age * 2.1) * 10.0)
        target_slot = self.slot_pos + sway

        if self.phase == "ENTER":
            to_slot = target_slot - self.position
            dist = to_slot.length()
            if dist < 14.0:
                self.phase = "FORMATION"
                self.position = pygame.Vector2(target_slot)
            else:
                perp = pygame.Vector2(-to_slot.y, to_slot.x).normalize() * math.sin(self.age * 5.0) * 65.0
                self.velocity = to_slot.normalize() * (ENEMY_ENTER_SPEED * self.wave_scale) + perp
                self.position += self.velocity * dt
                self.angle = pygame.Vector2(0, 1).angle_to(self.velocity)

        elif self.phase == "FORMATION":
            diff = target_slot - self.position
            self.velocity = diff * 5.0
            self.position += self.velocity * dt
            to_player = player_pos - self.position
            if to_player.length_squared() > 1:
                self.angle = pygame.Vector2(0, 1).angle_to(to_player)

            self.fire_timer -= dt
            if self.fire_timer <= 0:
                self.fire_timer = random.uniform(1.8, 3.3) / max(0.85, self.wave_scale)
                self._fire_at(player_pos, spawn_enemy_shot)

            self.dive_cooldown -= dt
            if self.dive_cooldown <= 0:
                self.phase = "DIVE"
                self.dive_timer = 0.0
                self.dive_fired = False
                aim = player_pos - self.position
                self.dive_dir = aim.normalize() if aim.length_squared() > 1 else pygame.Vector2(0, 1)

        elif self.phase == "DIVE":
            self.dive_timer += dt
            curve = pygame.Vector2(-self.dive_dir.y, self.dive_dir.x) * math.sin(self.dive_timer * 4.5) * 145.0
            speed = ENEMY_DIVE_SPEED * self.wave_scale * (1.15 if self.subtype == "viper" else 1.0)
            self.velocity = self.dive_dir * speed + curve
            self.position += self.velocity * dt
            self.angle = pygame.Vector2(0, 1).angle_to(self.velocity)

            if not self.dive_fired and self.dive_timer > 0.55:
                self.dive_fired = True
                self._fire_at(player_pos, spawn_enemy_shot)

            if self.position.y > SCREEN_HEIGHT + 45 or self.position.x < -60 or self.position.x > SCREEN_WIDTH + 60:
                self.position = pygame.Vector2(self.slot_pos.x, -36)
                self.phase = "ENTER"
                self.dive_cooldown = random.uniform(3.0, 6.5)

    def _fire_at(self, player_pos: pygame.Vector2, spawn_enemy_shot: callable) -> None:
        aim = player_pos - self.position
        if aim.length_squared() <= 1:
            return
        base_dir = aim.normalize()
        if self.subtype == "viper":
            for spread in (-10.0, 10.0):
                spawn_enemy_shot(self.position.x, self.position.y, base_dir.rotate(spread) * ENEMY_SHOT_SPEED)
        else:
            spawn_enemy_shot(self.position.x, self.position.y, base_dir * (ENEMY_SHOT_SPEED * 0.92))

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = offset
        c = pygame.Vector2(self.position.x + ox, self.position.y + oy)
        fwd = pygame.Vector2(0, 1).rotate(self.angle)
        side = fwd.rotate(90)
        r = self.radius
        col = COLOR_HULL if self.flash_timer > 0 else self.color

        if self.subtype == "viper":
            pts = [
                c + fwd * (r * 1.15),
                c + fwd * 2 + side * (r * 1.1),
                c - fwd * (r * 0.8) + side * (r * 0.55),
                c - fwd * (r * 0.45),
                c - fwd * (r * 0.8) - side * (r * 0.55),
                c + fwd * 2 - side * (r * 1.1),
            ]
            pygame.draw.polygon(screen, col, pts, width=2)
            pygame.draw.circle(screen, COLOR_CYAN, (int(c.x), int(c.y)), 3)
        else:
            pts = [
                c + fwd * r,
                c + side * (r * 0.95) - fwd * (r * 0.35),
                c - fwd * (r * 0.75) + side * (r * 0.35),
                c - fwd * (r * 0.75) - side * (r * 0.35),
                c - side * (r * 0.95) - fwd * (r * 0.35),
            ]
            pygame.draw.polygon(screen, col, pts, width=2)
            pygame.draw.line(screen, COLOR_CYAN, c + fwd * (r * 0.3), c - fwd * (r * 0.3), 2)


class BossCarrier(CircleShape):
    """BALTEUS-CLASS CARRIER: Armored Core ACS stagger + Galaga tractor pulse beam."""

    def __init__(self, wave_num: int) -> None:
        super().__init__(SCREEN_WIDTH / 2, -90, BOSS_RADIUS)
        tier = max(1, wave_num // 3)
        self.max_hp = BOSS_BASE_HP + (tier - 1) * 18
        self.hp = self.max_hp
        self.max_impact = BOSS_BASE_ACS + (tier - 1) * 30.0
        self.impact = 0.0
        self.stagger_timer = 0.0
        self.points_value = 1500 * tier

        self.age = 0.0
        self.entering = True
        self.flash_timer = 0.0
        self.fan_timer = 2.0
        self.beam_cycle_timer = 4.5
        self.beam_state = "IDLE"  # IDLE -> CHARGE -> ACTIVE
        self.beam_state_timer = 0.0
        self.beam_angle = 90.0  # downward
        self.escort_timer = 7.5

    @property
    def is_staggered(self) -> bool:
        return self.stagger_timer > 0.0

    def take_hit(self, damage: int, impact: float) -> tuple[bool, bool, bool]:
        self.flash_timer = 0.07
        newly_staggered = False
        direct_hit = self.is_staggered
        if direct_hit:
            self.hp -= damage * 2
        else:
            self.hp -= damage
            self.impact += impact
            if self.impact >= self.max_impact:
                self.impact = self.max_impact
                self.stagger_timer = BOSS_STAGGER_DURATION
                self.beam_state = "IDLE"
                newly_staggered = True

        return self.hp <= 0, newly_staggered, direct_hit

    def update_boss(
        self,
        dt: float,
        player: CircleShape,
        spawn_enemy_shot: Callable[[float, float, pygame.Vector2], None],
        spawn_escorts: Callable[[pygame.Vector2], None],
        escort_count: int,
    ) -> None:
        self.age += dt
        if self.flash_timer > 0:
            self.flash_timer = max(0.0, self.flash_timer - dt)

        if self.entering:
            self.position.y += 110.0 * dt
            if self.position.y >= 118.0:
                self.position.y = 118.0
                self.entering = False
            return

        # Patrol smoothly across upper arena
        target_x = SCREEN_WIDTH / 2 + math.sin(self.age * 0.65) * 340.0
        target_y = 116.0 + math.sin(self.age * 1.3) * 18.0
        self.position.x += (target_x - self.position.x) * min(1.0, 2.5 * dt)
        self.position.y += (target_y - self.position.y) * min(1.0, 2.5 * dt)

        if self.stagger_timer > 0:
            self.stagger_timer = max(0.0, self.stagger_timer - dt)
            if self.stagger_timer == 0:
                self.impact = 0.0
            return

        self.impact = max(0.0, self.impact - 4.5 * dt)

        # Coral radial fan
        self.fan_timer -= dt
        if self.fan_timer <= 0:
            self.fan_timer = 2.4
            aim = player.position - self.position
            base_dir = aim.normalize() if aim.length_squared() > 1 else pygame.Vector2(0, 1)
            for deg in (-28, -14, 0, 14, 28):
                spawn_enemy_shot(
                    self.position.x,
                    self.position.y + 26,
                    base_dir.rotate(deg) * (ENEMY_SHOT_SPEED * 0.95),
                )

        # Galaga-inspired Tractor / Coral Pulse Beam
        if self.beam_state == "IDLE":
            self.beam_cycle_timer -= dt
            if self.beam_cycle_timer <= 0:
                self.beam_state = "CHARGE"
                self.beam_state_timer = 1.15
                to_p = player.position - self.position
                self.beam_angle = pygame.Vector2(1, 0).angle_to(to_p) if to_p.length_squared() > 1 else 90.0
        elif self.beam_state == "CHARGE":
            self.beam_state_timer -= dt
            if self.beam_state_timer <= 0:
                self.beam_state = "ACTIVE"
                self.beam_state_timer = 2.1
        elif self.beam_state == "ACTIVE":
            self.beam_state_timer -= dt
            beam_dir = pygame.Vector2(1, 0).rotate(self.beam_angle)
            to_player = player.position - self.position
            dist = to_player.length()
            if 10 < dist < BOSS_TRACTOR_RANGE:
                ang_diff = abs((pygame.Vector2(1, 0).angle_to(to_player) - self.beam_angle + 180) % 360 - 180)
                if ang_diff < 18.0:
                    player.velocity -= to_player.normalize() * (BOSS_TRACTOR_PULL * dt)
            if self.beam_state_timer <= 0:
                self.beam_state = "IDLE"
                self.beam_cycle_timer = 4.6

        # Periodic Galaga escort deployment
        self.escort_timer -= dt
        if self.escort_timer <= 0:
            self.escort_timer = 8.0
            if escort_count < 4:
                spawn_escorts(self.position)

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = offset
        cx, cy = self.position.x + ox, self.position.y + oy

        # Draw tractor beam cone behind hull
        if self.beam_state in ("CHARGE", "ACTIVE"):
            beam_dir = pygame.Vector2(1, 0).rotate(self.beam_angle)
            left_edge = beam_dir.rotate(-17) * BOSS_TRACTOR_RANGE
            right_edge = beam_dir.rotate(17) * BOSS_TRACTOR_RANGE
            origin = pygame.Vector2(cx, cy + 16)
            p1 = origin + left_edge
            p2 = origin + right_edge
            if self.beam_state == "CHARGE":
                if int(self.beam_state_timer * 14) % 2 == 0:
                    pygame.draw.line(screen, COLOR_DIM, origin, p1, 1)
                    pygame.draw.line(screen, COLOR_DIM, origin, p2, 1)
            else:
                pygame.draw.polygon(screen, COLOR_CYAN, [origin, p1, p2], width=2)
                for ring_d in (110, 200, 290, 370):
                    r_p1 = origin + beam_dir.rotate(-16) * ring_d
                    r_p2 = origin + beam_dir.rotate(16) * ring_d
                    pygame.draw.line(screen, COLOR_VIOLET, r_p1, r_p2, 2)

        # Multi-layered armored carrier silhouette
        hull_col = COLOR_HULL if self.flash_timer > 0 else (
            COLOR_STAGGER if self.is_staggered and int(self.stagger_timer * 12) % 2 == 0 else COLOR_CORAL
        )
        outer = [
            (cx, cy - 42),
            (cx + 58, cy - 18),
            (cx + 70, cy + 14),
            (cx + 34, cy + 36),
            (cx, cy + 24),
            (cx - 34, cy + 36),
            (cx - 70, cy + 14),
            (cx - 58, cy - 18),
        ]
        pygame.draw.polygon(screen, hull_col, outer, width=3)

        wings = [
            (cx - 44, cy - 10),
            (cx + 44, cy - 10),
            (cx + 26, cy + 18),
            (cx - 26, cy + 18),
        ]
        pygame.draw.polygon(screen, COLOR_AMBER, wings, width=2)
        core_col = COLOR_EMERALD if not self.is_staggered else COLOR_CORAL
        pygame.draw.circle(screen, core_col, (int(cx), int(cy + 2)), 11, width=2)
        _ = Shot
