import json
import os
import random
import pygame
from asteroid import Asteroid
from asteroidfield import WaveDirector
from constants import (
    COLOR_AMBER,
    COLOR_BG,
    COLOR_CORAL,
    COLOR_CYAN,
    COLOR_EMERALD,
    COLOR_HULL,
    COLOR_STAGGER,
    COMBO_DECAY_TIME,
    FCS_LOCK_INTERVAL,
    FPS,
    HIGHSCORE_FILE,
    NEAR_MISS_COOLDOWN,
    NEAR_MISS_EXTRA_RADIUS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from effects import (
    Afterimage,
    FloatingText,
    Particle,
    PowerUp,
    ShockwaveRing,
    Starfield,
    spawn_explosion,
)
from hud import TacticalHUD
from player import Player
from sound import SoundBank


class Game:
    """RAVEN // GALAGA-DRIFT main game state machine and simulation loop."""

    def __init__(self, highscore_path: str = HIGHSCORE_FILE) -> None:
        if not pygame.get_init():
            pygame.init()
        if not pygame.font.get_init():
            pygame.font.init()

        self.highscore_path = highscore_path
        self.high_score = self._load_high_score()
        self.sound = SoundBank()
        self.hud = TacticalHUD()
        self.starfield = Starfield(SCREEN_WIDTH, SCREEN_HEIGHT)

        self.state = "TITLE"  # TITLE | PLAYING | PAUSED | GAME_OVER
        self.time_now = 0.0
        self.shake_timer = 0.0
        self.shake_intensity = 0.0
        self.near_miss_timer = 0.0

        self.score = 0
        self.combo = 1
        self.combo_timer = 0.0
        self.max_combo = 1

        self.asteroids = pygame.sprite.Group()
        self.enemies = pygame.sprite.Group()
        self.bosses = pygame.sprite.Group()
        self.shots = pygame.sprite.Group()
        self.enemy_shots = pygame.sprite.Group()
        self.missiles = pygame.sprite.Group()
        self.powerups = pygame.sprite.Group()

        self.particles: list[Particle] = []
        self.rings: list[ShockwaveRing] = []
        self.afterimages: list[Afterimage] = []
        self.floating_texts: list[FloatingText] = []

        self.player = Player(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.director = WaveDirector()

    def _load_high_score(self) -> int:
        try:
            if os.path.exists(self.highscore_path):
                with open(self.highscore_path, "r", encoding="utf-8") as fh:
                    return int(json.load(fh).get("high_score", 0))
        except (OSError, ValueError, TypeError):
            pass
        return 0

    def _save_high_score(self) -> None:
        try:
            with open(self.highscore_path, "w", encoding="utf-8") as fh:
                json.dump({"high_score": self.high_score}, fh)
        except OSError:
            pass

    def start_new_game(self) -> None:
        self.asteroids.empty()
        self.enemies.empty()
        self.bosses.empty()
        self.shots.empty()
        self.enemy_shots.empty()
        self.missiles.empty()
        self.powerups.empty()
        self.particles.clear()
        self.rings.clear()
        self.afterimages.clear()
        self.floating_texts.clear()

        self.score = 0
        self.combo = 1
        self.combo_timer = 0.0
        self.max_combo = 1
        self.shake_timer = 0.0
        self.near_miss_timer = 0.0

        self.player = Player(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.director = WaveDirector()
        self.director.start_wave(
            1,
            self.asteroids,
            self.enemies,
            self.bosses,
            sound_play=self.sound.play,
        )
        self.state = "PLAYING"

    def _add_shake(self, duration: float, intensity: float) -> None:
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def _award_points(self, base_points: int, x: float, y: float, label_prefix: str = "") -> None:
        earned = base_points * self.combo
        self.score += earned
        if self.score > self.high_score:
            self.high_score = self.score
        self.combo = min(12, self.combo + 1)
        self.combo_timer = COMBO_DECAY_TIME
        self.max_combo = max(self.max_combo, self.combo)

        msg = f"{label_prefix}+{earned}" if not label_prefix else f"{label_prefix} +{earned}"
        if self.combo >= 3:
            msg += f" x{self.combo}"
        self.floating_texts.append(FloatingText(x, y, msg, COLOR_STAGGER))

    def _spawn_enemy_shot(self, x: float, y: float, vel: pygame.Vector2) -> None:
        from shot import Shot

        s = Shot(x, y, vel, from_enemy=True, color=COLOR_CORAL)
        self.enemy_shots.add(s)

    def _all_lockable_targets(self) -> list:
        return list(self.bosses) + list(self.enemies) + list(self.asteroids)

    def _trigger_coral_shockwave(self, x: float, y: float) -> None:
        self.rings.append(ShockwaveRing(x, y, 135, COLOR_CORAL, duration=0.42, width=3))
        blast_pos = pygame.Vector2(x, y)
        for rock in list(self.asteroids):
            if rock.position.distance_to(blast_pos) <= 135 + rock.radius:
                destroyed, _, _ = rock.take_hit(1, 20.0)
                if destroyed:
                    self._destroy_asteroid(rock, allow_coral_chain=False)
        for enemy in list(self.enemies):
            if enemy.position.distance_to(blast_pos) <= 135 + enemy.radius:
                if enemy.take_hit(1):
                    self._destroy_enemy(enemy)

    def _destroy_asteroid(self, rock: Asteroid, allow_coral_chain: bool = True) -> None:
        pos = pygame.Vector2(rock.position)
        variant = rock.variant
        pts = rock.points_value
        children = rock.split()
        for c in children:
            self.asteroids.add(c)

        spawn_explosion(self.particles, pos.x, pos.y, rock.color, count=18)
        self._award_points(pts, pos.x, pos.y)
        self.sound.play("explosion_small" if children else "explosion_big")
        self._add_shake(0.14, 4.0)

        if variant == "coral":
            if allow_coral_chain:
                self._trigger_coral_shockwave(pos.x, pos.y)
            if random.random() < 0.42:
                self.powerups.add(PowerUp(pos.x, pos.y))
        elif not children and random.random() < 0.14:
            self.powerups.add(PowerUp(pos.x, pos.y))

    def _destroy_enemy(self, enemy) -> None:
        pos = pygame.Vector2(enemy.position)
        enemy.kill()
        spawn_explosion(self.particles, pos.x, pos.y, enemy.color, count=22)
        self.rings.append(ShockwaveRing(pos.x, pos.y, 46, enemy.color, duration=0.3, width=2))
        self._award_points(enemy.points_value, pos.x, pos.y)
        self.sound.play("explosion_small")
        self._add_shake(0.16, 4.5)
        if random.random() < 0.22:
            self.powerups.add(PowerUp(pos.x, pos.y))

    def _destroy_boss(self, boss) -> None:
        pos = pygame.Vector2(boss.position)
        boss.kill()
        for _ in range(3):
            ox = pos.x + random.uniform(-42, 42)
            oy = pos.y + random.uniform(-24, 24)
            spawn_explosion(self.particles, ox, oy, random.choice([COLOR_CORAL, COLOR_AMBER, COLOR_CYAN]), count=26)
        self.rings.append(ShockwaveRing(pos.x, pos.y, 220, COLOR_CORAL, duration=0.65, width=4))
        self.rings.append(ShockwaveRing(pos.x, pos.y, 160, COLOR_STAGGER, duration=0.5, width=3))
        self._award_points(boss.points_value, pos.x, pos.y, "CARRIER DOWN!")
        self.sound.play("explosion_big")
        self._add_shake(0.45, 11.0)
        self.powerups.add(PowerUp(pos.x, pos.y, kind="WINGMAN"))

    def _damage_player(self) -> None:
        absorbed, dead = self.player.take_damage()
        if absorbed:
            spawn_explosion(self.particles, self.player.position.x, self.player.position.y, COLOR_EMERALD, count=20)
            self.floating_texts.append(FloatingText(self.player.position.x, self.player.position.y, "WINGMAN SAVED!", COLOR_EMERALD))
            self.sound.play("player_hit")
            self._add_shake(0.24, 6.0)
            return

        if not self.player.is_invulnerable or dead or self.player.invuln_timer >= 2.0:
            spawn_explosion(self.particles, self.player.position.x, self.player.position.y, COLOR_CORAL, count=26)
            self.rings.append(ShockwaveRing(self.player.position.x, self.player.position.y, 70, COLOR_CORAL, duration=0.35, width=3))
            self._add_shake(0.32, 8.5)
            self.combo = 1
            self.combo_timer = 0.0
            if dead:
                self.sound.play("game_over")
                self._save_high_score()
                self.state = "GAME_OVER"
            else:
                self.sound.play("player_hit")

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Process one pygame event. Returns False if game should quit."""
        if event.type == pygame.QUIT:
            self._save_high_score()
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_m:
                self.sound.toggle_mute()

            if self.state == "TITLE":
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.start_new_game()
            elif self.state == "PLAYING":
                if event.key in (pygame.K_p, pygame.K_ESCAPE):
                    self.state = "PAUSED"
                elif event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                    self.player.trigger_quick_boost(
                        self.afterimages,
                        self.particles,
                        self.rings,
                        self.sound.play,
                    )
                elif event.key == pygame.K_e:
                    self.player.fcs_locking = True
                    self.player.fcs_lock_timer = 0.0
                    self.player.acquire_fcs_lock(self._all_lockable_targets(), self.sound.play)
            elif self.state == "PAUSED":
                if event.key in (pygame.K_p, pygame.K_ESCAPE):
                    self.state = "PLAYING"
                elif event.key == pygame.K_r:
                    self.start_new_game()
            elif self.state == "GAME_OVER":
                if event.key in (pygame.K_r, pygame.K_RETURN):
                    self.start_new_game()

        elif event.type == pygame.KEYUP and self.state == "PLAYING":
            if event.key == pygame.K_e and self.player.fcs_locking:
                self.player.fcs_locking = False
                for m in self.player.fire_fcs_salvo(self._all_lockable_targets(), self.particles, self.sound.play):
                    self.missiles.add(m)

        return True

    def step(self, dt: float, keys=None) -> None:
        """Advance simulation by dt seconds (clamped for stability & testable headlessly)."""
        dt = min(dt, 0.05)
        self.time_now += dt

        if self.state == "TITLE":
            self.starfield.update(dt, pygame.Vector2(30, 0))
            return
        if self.state != "PLAYING":
            return

        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer == 0:
                self.shake_intensity = 0.0

        if self.near_miss_timer > 0:
            self.near_miss_timer = max(0.0, self.near_miss_timer - dt)

        if self.combo > 1:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo = 1
                self.combo_timer = 0.0

        # FCS continuous lock acquisition while holding E
        if self.player.fcs_locking:
            self.player.fcs_lock_timer += dt
            if self.player.fcs_lock_timer >= FCS_LOCK_INTERVAL:
                self.player.fcs_lock_timer = 0.0
                self.player.acquire_fcs_lock(self._all_lockable_targets(), self.sound.play)

        # Update player & shots
        new_shots = self.player.update(dt, keys=keys, particles=self.particles, sound_play=self.sound.play)
        for s in new_shots:
            self.shots.add(s)

        self.starfield.update(dt, self.player.velocity)
        self.shots.update(dt)
        self.enemy_shots.update(dt)
        self.missiles.update(dt)
        self.asteroids.update(dt)
        self.powerups.update(dt)

        for enemy in list(self.enemies):
            enemy.update_ai(dt, self.player.position, self._spawn_enemy_shot)

        for boss in list(self.bosses):
            boss.update_boss(
                dt,
                self.player,
                self._spawn_enemy_shot,
                lambda pos: self.director.spawn_boss_escorts(pos, self.enemies),
                len(self.enemies),
            )

        self.director.update(dt, self.asteroids, self.enemies, self.bosses, sound_play=self.sound.play)

        self.particles = [p for p in self.particles if p.update(dt)]
        self.rings = [r for r in self.rings if r.update(dt)]
        self.afterimages = [a for a in self.afterimages if a.update(dt)]
        self.floating_texts = [t for t in self.floating_texts if t.update(dt)]

        self._resolve_collisions()

    def _resolve_collisions(self) -> None:
        # Player projectiles (shots + homing missiles) vs Asteroids / Enemies / Bosses
        projectiles = list(self.shots) + list(self.missiles)
        for proj in projectiles:
            if not proj.alive():
                continue
            hit = False

            for boss in list(self.bosses):
                if boss.collision_check(proj):
                    proj.kill()
                    self.player.shots_hit += 1
                    hit = True
                    destroyed, staggered, direct = boss.take_hit(proj.damage, proj.impact)
                    spawn_explosion(self.particles, proj.position.x, proj.position.y, COLOR_STAGGER if direct else COLOR_AMBER, count=8)
                    if staggered:
                        self.sound.play("stagger_break")
                        self.rings.append(ShockwaveRing(boss.position.x, boss.position.y, 130, COLOR_STAGGER, duration=0.45, width=3))
                        self.floating_texts.append(FloatingText(boss.position.x, boss.position.y - 25, "ACS STAGGERED!", COLOR_STAGGER))
                        self._add_shake(0.28, 8.0)
                    elif direct:
                        self.floating_texts.append(FloatingText(proj.position.x, proj.position.y, "DIRECT HIT!", COLOR_CORAL))
                    if destroyed:
                        self._destroy_boss(boss)
                    break
            if hit:
                continue

            for enemy in list(self.enemies):
                if enemy.collision_check(proj):
                    proj.kill()
                    self.player.shots_hit += 1
                    hit = True
                    if enemy.take_hit(proj.damage):
                        self._destroy_enemy(enemy)
                    else:
                        spawn_explosion(self.particles, proj.position.x, proj.position.y, COLOR_AMBER, count=6)
                    break
            if hit:
                continue

            for rock in list(self.asteroids):
                if rock.collision_check(proj):
                    proj.kill()
                    self.player.shots_hit += 1
                    destroyed, staggered, direct = rock.take_hit(proj.damage, proj.impact)
                    spawn_explosion(self.particles, proj.position.x, proj.position.y, COLOR_STAGGER if direct else COLOR_HULL, count=6)
                    if staggered:
                        self.sound.play("stagger_break")
                        self.floating_texts.append(FloatingText(rock.position.x, rock.position.y - 16, "STAGGERED!", COLOR_STAGGER))
                    elif direct:
                        self.floating_texts.append(FloatingText(proj.position.x, proj.position.y, "DIRECT HIT!", COLOR_CORAL))
                    if destroyed:
                        self._destroy_asteroid(rock)
                    break

        # PowerUps vs Player
        for pu in list(self.powerups):
            if self.player.collision_check(pu):
                msg = self.player.apply_powerup(pu.kind)
                pu.kill()
                self.sound.play("powerup")
                self.floating_texts.append(FloatingText(pu.position.x, pu.position.y, msg, pu.color))
                self.rings.append(ShockwaveRing(pu.position.x, pu.position.y, 48, pu.color, duration=0.3, width=2))

        # Hostile collisions & Near-Miss graze check
        if not self.player.is_invulnerable:
            for es in list(self.enemy_shots):
                if self.player.collision_check(es):
                    es.kill()
                    self._damage_player()
                    return

            for enemy in list(self.enemies):
                if self.player.collision_check(enemy):
                    self._destroy_enemy(enemy)
                    self._damage_player()
                    return

            for boss in list(self.bosses):
                if self.player.collision_check(boss):
                    self._damage_player()
                    return

            for rock in list(self.asteroids):
                dist = self.player.position.distance_to(rock.position)
                if dist <= self.player.radius + rock.radius:
                    self._damage_player()
                    return
                if self.near_miss_timer <= 0 and dist <= self.player.radius + rock.radius + NEAR_MISS_EXTRA_RADIUS:
                    self.near_miss_timer = NEAR_MISS_COOLDOWN
                    self.sound.play("near_miss")
                    self._award_points(35, self.player.position.x, self.player.position.y - 16, "NEAR MISS")

    def render(self, screen: pygame.Surface) -> None:
        screen.fill(COLOR_BG)
        ox = int(random.uniform(-self.shake_intensity, self.shake_intensity)) if self.shake_timer > 0 else 0
        oy = int(random.uniform(-self.shake_intensity, self.shake_intensity)) if self.shake_timer > 0 else 0
        offset = (ox, oy)

        self.starfield.draw(screen, offset=offset)

        if self.state == "TITLE":
            self.hud.draw_title_overlay(screen, self.high_score)
            return

        for ring in self.rings:
            ring.draw(screen, offset=offset)
        for img in self.afterimages:
            img.draw(screen, offset=offset)
        for p in self.particles:
            p.draw(screen, offset=offset)
        for pu in self.powerups:
            pu.draw(screen, offset=offset)
        for rock in self.asteroids:
            rock.draw(screen, offset=offset)
        for enemy in self.enemies:
            enemy.draw(screen, offset=offset)
        for boss in self.bosses:
            boss.draw(screen, offset=offset)
        for s in self.shots:
            s.draw(screen, offset=offset)
        for es in self.enemy_shots:
            es.draw(screen, offset=offset)
        for m in self.missiles:
            m.draw(screen, offset=offset)

        self.player.draw(screen, offset=offset)
        self.hud.draw_fcs_locks(screen, self.player.fcs_targets, self.time_now, offset=offset)

        for ft in self.floating_texts:
            ft.draw(screen, self.hud.font_xs, offset=offset)

        boss_active = next(iter(self.bosses), None)
        self.hud.draw_gameplay_hud(
            screen,
            self.player,
            self.score,
            self.high_score,
            self.director.wave,
            self.combo,
            self.combo_timer,
            self.sound.muted,
            boss=boss_active,
            wave_banner=self.director.wave_banner_text,
            wave_banner_timer=self.director.wave_banner_timer,
        )

        if self.state == "PAUSED":
            self.hud.draw_pause_overlay(screen)
        elif self.state == "GAME_OVER":
            acc = (self.player.shots_hit / self.player.shots_fired * 100.0) if self.player.shots_fired > 0 else 0.0
            self.hud.draw_game_over_overlay(
                screen,
                self.score,
                self.high_score,
                self.director.wave,
                self.max_combo,
                acc,
            )


def main() -> None:
    game = Game()
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("RAVEN // GALAGA-DRIFT")
    clock = pygame.time.Clock()

    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if not game.handle_event(event):
                running = False
                break
        if not running:
            break

        keys = pygame.key.get_pressed()
        game.step(dt, keys=keys)
        game.render(screen)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
