from collections.abc import Callable
import math
import random
import pygame
from circleshape import CircleShape
from constants import (
    COLOR_AMBER,
    COLOR_CORAL,
    COLOR_CYAN,
    COLOR_EMERALD,
    COLOR_HULL,
    EN_MAX,
    EN_OVERHEAT_DELAY,
    EN_OVERHEAT_REGEN_RATE,
    EN_REGEN_RATE,
    FCS_LOCK_INTERVAL,
    FCS_LOCK_RANGE,
    FCS_MAX_LOCKS,
    FCS_POD_COST,
    FCS_POD_COOLDOWN,
    PLAYER_BRAKE_THRUST,
    PLAYER_DRAG,
    PLAYER_MAX_LIVES,
    PLAYER_MAX_SPEED,
    PLAYER_RADIUS,
    PLAYER_RESPAWN_INVULN,
    PLAYER_SHOOT_COOLDOWN,
    PLAYER_SHOOT_SPEED,
    PLAYER_STARTING_LIVES,
    PLAYER_THRUST,
    PLAYER_TURN_SPEED,
    POWERUP_DURATION,
    QUICK_BOOST_COOLDOWN,
    QUICK_BOOST_COST,
    QUICK_BOOST_IFRAMES,
    QUICK_BOOST_SPEED,
)
from effects import Afterimage, Particle, ShockwaveRing
from shot import HomingMissile, Shot


class Player(CircleShape):
    """RAVEN-01 Armored Core vector starfighter with Quick Boost, FCS missiles & Galaga Wingman."""

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y, PLAYER_RADIUS)
        self.rotation = 180.0  # facing up (screen -Y)
        self.lives = PLAYER_STARTING_LIVES
        self.invuln_timer = PLAYER_RESPAWN_INVULN
        self.thrusting = False

        # Energy & Quick Boost
        self.en = EN_MAX
        self.overheat_timer = 0.0
        self.boost_cooldown = 0.0
        self.boost_iframes = 0.0

        # Primary cannon
        self.shoot_timer = 0.0
        self.shots_fired = 0
        self.shots_hit = 0

        # FCS Multi-Lock Missile Pod
        self.fcs_locking = False
        self.fcs_targets: list[CircleShape] = []
        self.fcs_lock_timer = 0.0
        self.fcs_cooldown = 0.0

        # Power-ups & Galaga Wingman
        self.has_wingman = False
        self.wingman_angle = 0.0
        self.spread_timer = 0.0
        self.overdrive_timer = 0.0

    @property
    def is_invulnerable(self) -> bool:
        return self.invuln_timer > 0.0 or self.boost_iframes > 0.0

    @property
    def is_overheated(self) -> bool:
        return self.overheat_timer > 0.0

    def triangle(self) -> list[pygame.Vector2]:
        forward = pygame.Vector2(0, 1).rotate(self.rotation)
        right = pygame.Vector2(0, 1).rotate(self.rotation + 90) * self.radius / 1.35
        nose = self.position + forward * (self.radius * 1.15)
        left_wing = self.position - forward * (self.radius * 0.85) - right
        right_wing = self.position - forward * (self.radius * 0.85) + right
        return [nose, left_wing, right_wing]

    def wingman_position(self) -> pygame.Vector2:
        side = pygame.Vector2(0, 1).rotate(self.rotation + 90)
        bob = math.sin(self.wingman_angle) * 5.0
        return self.position + side * 34.0 + pygame.Vector2(0, 1).rotate(self.rotation) * (-8.0 + bob)

    def _consume_en(self, amount: float) -> bool:
        if self.is_overheated or self.en < amount * 0.5:
            return False
        self.en -= amount
        if self.en <= 0.0:
            self.en = 0.0
            self.overheat_timer = EN_OVERHEAT_DELAY
        return True

    def trigger_quick_boost(
        self,
        afterimages: list[Afterimage],
        particles: list[Particle],
        rings: list[ShockwaveRing],
        sound_play: Callable[[str], None],
    ) -> bool:
        if self.boost_cooldown > 0.0 or not self._consume_en(QUICK_BOOST_COST):
            return False

        forward = pygame.Vector2(0, 1).rotate(self.rotation)
        boost_dir = self.velocity.normalize() if self.velocity.length() > 45.0 else forward
        self.velocity = boost_dir * QUICK_BOOST_SPEED
        self.boost_cooldown = QUICK_BOOST_COOLDOWN
        self.boost_iframes = QUICK_BOOST_IFRAMES

        for i in range(3):
            offset_pts = [p - boost_dir * (i * 10.0) for p in self.triangle()]
            afterimages.append(Afterimage(offset_pts, COLOR_CYAN, lifetime=0.22 + i * 0.04))
        rings.append(ShockwaveRing(self.position.x, self.position.y, 44, COLOR_CYAN, duration=0.24, width=2))
        for _ in range(14):
            jitter = -boost_dir.rotate(random.uniform(-35, 35)) * random.uniform(120, 320)
            particles.append(Particle(self.position.x, self.position.y, jitter.x, jitter.y, COLOR_CYAN, 0.3, 2.8))
        sound_play("quick_boost")
        return True

    def acquire_fcs_lock(self, candidates: list[CircleShape], sound_play: callable) -> None:
        self.fcs_targets = [t for t in self.fcs_targets if t.alive() and self.position.distance_to(t.position) <= FCS_LOCK_RANGE]
        if len(self.fcs_targets) >= FCS_MAX_LOCKS:
            return
        in_range = [
            t for t in candidates
            if t.alive() and t not in self.fcs_targets and self.position.distance_to(t.position) <= FCS_LOCK_RANGE
        ]
        if not in_range:
            return
        in_range.sort(key=lambda t: self.position.distance_to(t.position))
        self.fcs_targets.append(in_range[0])
        sound_play("fcs_lock")

    def fire_fcs_salvo(
        self,
        candidates: list[CircleShape],
        trail_particles: list[Particle],
        sound_play: Callable[[str], None],
    ) -> list[HomingMissile]:
        if self.fcs_cooldown > 0.0:
            self.fcs_targets.clear()
            return []

        targets = [t for t in self.fcs_targets if t.alive()]
        if not targets:
            # Instant tap-fire auto-sweeps nearby targets!
            in_range = [t for t in candidates if t.alive() and self.position.distance_to(t.position) <= FCS_LOCK_RANGE]
            in_range.sort(key=lambda t: self.position.distance_to(t.position))
            targets = in_range[:FCS_MAX_LOCKS]

        self.fcs_targets.clear()
        if not targets or not self._consume_en(FCS_POD_COST):
            return []

        self.fcs_cooldown = FCS_POD_COOLDOWN
        launched: list[HomingMissile] = []
        count = max(2, len(targets))
        for idx in range(count):
            tgt = targets[idx % len(targets)]
            side_sign = -1 if idx % 2 == 0 else 1
            spread_angle = self.rotation + side_sign * (42.0 + (idx // 2) * 22.0)
            m = HomingMissile(self.position.x, self.position.y, spread_angle, target=tgt, trail_particles=trail_particles)
            launched.append(m)
        sound_play("missile_launch")
        return launched

    def shoot(self, sound_play: callable) -> list[Shot]:
        cooldown = PLAYER_SHOOT_COOLDOWN * (0.52 if self.overdrive_timer > 0 else 1.0)
        self.shoot_timer = cooldown
        forward = pygame.Vector2(0, 1).rotate(self.rotation)
        nose = self.position + forward * (self.radius + 4)

        spawned: list[Shot] = []
        if self.spread_timer > 0:
            for deg in (-14.0, 0.0, 14.0):
                spawned.append(Shot(nose.x, nose.y, forward.rotate(deg) * PLAYER_SHOOT_SPEED))
        else:
            spawned.append(Shot(nose.x, nose.y, forward * PLAYER_SHOOT_SPEED))

        if self.has_wingman:
            wp = self.wingman_position()
            spawned.append(Shot(wp.x, wp.y, forward * PLAYER_SHOOT_SPEED, color=COLOR_EMERALD))

        self.shots_fired += len(spawned)
        sound_play("shoot")
        return spawned

    def apply_powerup(self, kind: str) -> str:
        if kind == "WINGMAN":
            self.has_wingman = True
            return "WINGMAN ONLINE"
        if kind == "SPREAD":
            self.spread_timer = POWERUP_DURATION
            return "SPREAD CANNON"
        if kind == "OVERDRIVE":
            self.overdrive_timer = POWERUP_DURATION
            self.en = EN_MAX
            self.overheat_timer = 0.0
            return "CORAL OVERDRIVE"
        if kind == "REPAIR":
            if self.lives < PLAYER_MAX_LIVES:
                self.lives += 1
                return "HULL REPAIRED +1"
            self.invuln_timer = max(self.invuln_timer, 3.0)
            return "AEGIS SHIELD"
        return kind

    def take_damage(self) -> tuple[bool, bool]:
        """Returns (absorbed_by_wingman, game_over)."""
        if self.is_invulnerable:
            return False, False
        if self.has_wingman:
            self.has_wingman = False
            self.invuln_timer = 1.4
            return True, False
        self.lives -= 1
        self.invuln_timer = PLAYER_RESPAWN_INVULN
        self.fcs_targets.clear()
        return False, self.lives <= 0

    def update(
        self,
        dt: float,
        keys: pygame.key.ScancodeWrapper | None = None,
        particles: list[Particle] | None = None,
        sound_play: Callable[[str], None] | None = None,
    ) -> list[Shot]:
        # Cooldowns & energy regen
        self.shoot_timer = max(0.0, self.shoot_timer - dt)
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.boost_cooldown = max(0.0, self.boost_cooldown - dt)
        self.boost_iframes = max(0.0, self.boost_iframes - dt)
        self.fcs_cooldown = max(0.0, self.fcs_cooldown - dt)
        self.spread_timer = max(0.0, self.spread_timer - dt)
        self.overdrive_timer = max(0.0, self.overdrive_timer - dt)
        self.wingman_angle += 4.5 * dt

        if self.overheat_timer > 0.0:
            self.overheat_timer = max(0.0, self.overheat_timer - dt)
            if self.overheat_timer == 0.0:
                self.en = max(self.en, 25.0)
        else:
            regen = EN_REGEN_RATE * (1.55 if self.overdrive_timer > 0 else 1.0)
            if self.en < EN_MAX:
                self.en = min(EN_MAX, self.en + (EN_OVERHEAT_REGEN_RATE if self.en < 15 else regen) * dt)

        self.thrusting = False
        new_shots: list[Shot] = []

        if keys is not None:
            if keys[pygame.K_a] or keys[pygame.K_LEFT]:
                self.rotation -= PLAYER_TURN_SPEED * dt
            if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
                self.rotation += PLAYER_TURN_SPEED * dt

            forward = pygame.Vector2(0, 1).rotate(self.rotation)
            if keys[pygame.K_w] or keys[pygame.K_UP]:
                self.velocity += forward * PLAYER_THRUST * dt
                self.thrusting = True
                if particles is not None and random.random() < 0.7:
                    exhaust_pos = self.position - forward * (self.radius * 0.85)
                    ex_vel = -forward * random.uniform(90, 190) + pygame.Vector2(random.uniform(-30, 30), random.uniform(-30, 30))
                    col = COLOR_CORAL if self.overdrive_timer > 0 else COLOR_AMBER
                    particles.append(Particle(exhaust_pos.x, exhaust_pos.y, ex_vel.x, ex_vel.y, col, 0.22, 2.4))
            if keys[pygame.K_s] or keys[pygame.K_DOWN]:
                self.velocity -= forward * PLAYER_BRAKE_THRUST * dt

            if keys[pygame.K_SPACE] and self.shoot_timer <= 0.0 and sound_play is not None:
                new_shots = self.shoot(sound_play)

        # Newtonian drag + speed clamp (allow temporary spike during quick boost)
        self.velocity *= max(0.0, 1.0 - PLAYER_DRAG * dt)
        cap = QUICK_BOOST_SPEED if self.boost_iframes > 0 else PLAYER_MAX_SPEED
        if self.velocity.length() > cap:
            self.velocity.scale_to_length(cap)

        self.position += self.velocity * dt
        self.wrap_position()
        return new_shots

    def draw(self, screen: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> None:
        ox, oy = offset
        if self.invuln_timer > 0 and int(self.invuln_timer * 14) % 2 == 0 and self.boost_iframes <= 0:
            return

        forward = pygame.Vector2(0, 1).rotate(self.rotation)
        right = pygame.Vector2(0, 1).rotate(self.rotation + 90)
        c = pygame.Vector2(self.position.x + ox, self.position.y + oy)

        # Main delta AC hull
        hull_pts = [
            c + forward * (self.radius * 1.25),
            c + forward * 2 + right * (self.radius * 0.52),
            c - forward * (self.radius * 0.85) + right * (self.radius * 0.92),
            c - forward * (self.radius * 0.48),
            c - forward * (self.radius * 0.85) - right * (self.radius * 0.92),
            c + forward * 2 - right * (self.radius * 0.52),
        ]
        hull_color = COLOR_CYAN if self.boost_iframes > 0 else (COLOR_CORAL if self.overdrive_timer > 0 else COLOR_HULL)
        pygame.draw.polygon(screen, hull_color, hull_pts, width=2)

        # Cockpit & core accent
        pygame.draw.line(screen, COLOR_CYAN, c + forward * (self.radius * 0.55), c - forward * 3, 2)

        # Thruster flame cone
        if self.thrusting:
            flame_len = random.uniform(12, 22)
            flame = [
                c - forward * (self.radius * 0.58) + right * 4,
                c - forward * (self.radius * 0.58 + flame_len),
                c - forward * (self.radius * 0.58) - right * 4,
            ]
            pygame.draw.polygon(screen, COLOR_AMBER, flame, width=2)

        # Shield ring when invulnerable
        if self.invuln_timer > 0:
            pygame.draw.circle(screen, COLOR_CYAN, (int(c.x), int(c.y)), self.radius + 7, width=1)

        # Galaga Wingman drone
        if self.has_wingman:
            wc = self.wingman_position() + pygame.Vector2(ox, oy)
            w_pts = [
                wc + forward * 9,
                wc - forward * 6 + right * 7,
                wc - forward * 6 - right * 7,
            ]
            pygame.draw.polygon(screen, COLOR_EMERALD, w_pts, width=2)
