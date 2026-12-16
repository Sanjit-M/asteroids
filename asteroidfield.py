from collections.abc import Callable
import random
import pygame
from asteroid import Asteroid
from constants import (
    ASTEROID_KINDS,
    ASTEROID_MAX_RADIUS,
    ASTEROID_MIN_RADIUS,
    ASTEROID_SPAWN_RATE,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from enemies import BossCarrier, GalagaFighter


class WaveDirector:
    """Orchestrates escalating Waves: Asteroid drifts, Galaga squadrons, and Balteus Carriers."""

    edges = [
        (pygame.Vector2(1, 0), lambda t: pygame.Vector2(-ASTEROID_MAX_RADIUS, t * SCREEN_HEIGHT)),
        (pygame.Vector2(-1, 0), lambda t: pygame.Vector2(SCREEN_WIDTH + ASTEROID_MAX_RADIUS, t * SCREEN_HEIGHT)),
        (pygame.Vector2(0, 1), lambda t: pygame.Vector2(t * SCREEN_WIDTH, -ASTEROID_MAX_RADIUS)),
        (pygame.Vector2(0, -1), lambda t: pygame.Vector2(t * SCREEN_WIDTH, SCREEN_HEIGHT + ASTEROID_MAX_RADIUS)),
    ]

    def __init__(self) -> None:
        self.wave = 1
        self.wave_banner_timer = 0.0
        self.wave_banner_text = ""
        self.wave_clear_delay = 0.0
        self.ambient_spawn_timer = 0.0
        self.ambient_rocks_left = 0

    def start_wave(
        self,
        wave_num: int,
        asteroids_group: pygame.sprite.Group,
        enemies_group: pygame.sprite.Group,
        boss_group: pygame.sprite.Group,
        sound_play: Callable[[str], None] | None = None,
    ) -> None:
        self.wave = wave_num
        self.ambient_spawn_timer = 0.0
        self.wave_banner_timer = 2.6

        if wave_num % 3 == 0:
            self.wave_banner_text = f"WAVE {wave_num:02d} // WARNING: BALTEUS-CLASS CARRIER"
            boss = BossCarrier(wave_num)
            boss_group.add(boss)
            self._spawn_galaga_squadron(wave_num, enemies_group, count_override=4)
            self.ambient_rocks_left = 3
            for _ in range(2):
                self._spawn_asteroid(asteroids_group, force_variant="coral" if random.random() < 0.5 else "rocky")
            if sound_play is not None:
                sound_play("boss_warning")
        else:
            self.wave_banner_text = f"WAVE {wave_num:02d} // SORTIE ENGAGED"
            initial_rocks = min(7, 3 + wave_num)
            self.ambient_rocks_left = min(6, 2 + wave_num // 2)
            for _ in range(initial_rocks):
                self._spawn_asteroid(asteroids_group)
            self._spawn_galaga_squadron(wave_num, enemies_group)

    def _pick_variant(self) -> str:
        roll = random.random()
        if self.wave == 1:
            return "coral" if roll < 0.28 else "rocky"
        if roll < 0.24:
            return "coral"
        if roll < 0.50:
            return "armored"
        return "rocky"

    def _spawn_asteroid(
        self,
        asteroids_group: pygame.sprite.Group,
        force_variant: str | None = None,
    ) -> Asteroid:
        base_dir, pos_fn = random.choice(self.edges)
        speed = random.randint(45, 95) + min(55, (self.wave - 1) * 9)
        vel = base_dir.rotate(random.randint(-32, 32)) * speed
        pos = pos_fn(random.uniform(0.08, 0.92))
        kind = random.randint(2 if self.wave >= 2 else 1, ASTEROID_KINDS)
        variant = force_variant or self._pick_variant()
        rock = Asteroid(pos.x, pos.y, ASTEROID_MIN_RADIUS * kind, variant=variant)
        rock.velocity = vel
        asteroids_group.add(rock)
        return rock

    def _spawn_galaga_squadron(
        self,
        wave_num: int,
        enemies_group: pygame.sprite.Group,
        count_override: int | None = None,
    ) -> None:
        count = count_override or min(10, 4 + wave_num)
        wave_scale = 1.0 + min(0.55, (wave_num - 1) * 0.08)
        cols = min(count, 6)
        spacing_x = 130
        start_x = SCREEN_WIDTH / 2 - ((cols - 1) * spacing_x) / 2

        for i in range(count):
            row = i // cols
            col = i % cols
            slot = pygame.Vector2(start_x + col * spacing_x, 96 + row * 56)
            spawn_x = -40 if i % 2 == 0 else SCREEN_WIDTH + 40
            spawn_y = random.uniform(40, 220)
            subtype = "viper" if (wave_num >= 2 and i % 3 == 0) else "wasp"
            fighter = GalagaFighter(spawn_x, spawn_y, slot, subtype=subtype, wave_scale=wave_scale)
            enemies_group.add(fighter)

    def spawn_boss_escorts(
        self,
        carrier_pos: pygame.Vector2,
        enemies_group: pygame.sprite.Group,
    ) -> None:
        wave_scale = 1.0 + min(0.55, (self.wave - 1) * 0.08)
        for sign in (-1, 1):
            slot = pygame.Vector2(
                max(100, min(SCREEN_WIDTH - 100, carrier_pos.x + sign * 180)),
                155.0,
            )
            fighter = GalagaFighter(carrier_pos.x + sign * 50, carrier_pos.y + 20, slot, subtype="wasp", wave_scale=wave_scale)
            enemies_group.add(fighter)

    def update(
        self,
        dt: float,
        asteroids_group: pygame.sprite.Group,
        enemies_group: pygame.sprite.Group,
        boss_group: pygame.sprite.Group,
        sound_play: Callable[[str], None] | None = None,
    ) -> None:
        if self.wave_banner_timer > 0:
            self.wave_banner_timer = max(0.0, self.wave_banner_timer - dt)

        if self.ambient_rocks_left > 0:
            self.ambient_spawn_timer += dt
            if self.ambient_spawn_timer >= ASTEROID_SPAWN_RATE:
                self.ambient_spawn_timer = 0.0
                self.ambient_rocks_left -= 1
                self._spawn_asteroid(asteroids_group)

        active_hostiles = len(asteroids_group) + len(enemies_group) + len(boss_group)
        if active_hostiles == 0 and self.ambient_rocks_left == 0:
            self.wave_clear_delay += dt
            if self.wave_clear_delay >= 1.1:
                self.wave_clear_delay = 0.0
                self.start_wave(self.wave + 1, asteroids_group, enemies_group, boss_group, sound_play=sound_play)
        else:
            self.wave_clear_delay = 0.0
