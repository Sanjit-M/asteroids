import os
import tempfile
import unittest
import pygame

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from asteroid import Asteroid
from circleshape import CircleShape
from constants import (
    ASTEROID_MIN_RADIUS,
    EN_MAX,
    QUICK_BOOST_COST,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from effects import Afterimage, Particle, ShockwaveRing
from enemies import BossCarrier, GalagaFighter
from main import Game
from player import Player
from shot import HomingMissile


class TestPhysicsAndShapes(unittest.TestCase):
    def test_collision_check_and_wrap_position(self) -> None:
        a = CircleShape(100, 100, 15)
        b = CircleShape(125, 100, 10)
        c = CircleShape(140, 100, 10)
        self.assertTrue(a.collision_check(b))
        self.assertFalse(a.collision_check(c))

        a.position = pygame.Vector2(-20, SCREEN_HEIGHT + 25)
        a.wrap_position(margin=10)
        self.assertEqual(a.position.x, SCREEN_WIDTH + 10)
        self.assertEqual(a.position.y, -10)


class TestPlayerAndArmoredCoreMechanics(unittest.TestCase):
    def test_quick_boost_consumes_en_grants_iframes_and_overheats(self) -> None:
        p = Player(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        p.invuln_timer = 0.0
        afterimages: list[Afterimage] = []
        particles: list[Particle] = []
        rings: list[ShockwaveRing] = []

        ok = p.trigger_quick_boost(afterimages, particles, rings, lambda _n: None)
        self.assertTrue(ok)
        self.assertAlmostEqual(p.en, EN_MAX - QUICK_BOOST_COST, places=4)
        self.assertTrue(p.is_invulnerable)
        self.assertEqual(len(afterimages), 3)
        self.assertGreater(len(particles), 0)

        # Drain EN completely to verify overheat state
        p.boost_cooldown = 0.0
        p.trigger_quick_boost(afterimages, particles, rings, lambda _n: None)
        p.boost_cooldown = 0.0
        p.trigger_quick_boost(afterimages, particles, rings, lambda _n: None)
        self.assertTrue(p.is_overheated)
        self.assertFalse(p.trigger_quick_boost(afterimages, particles, rings, lambda _n: None))

    def test_wingman_absorbs_lethal_hit(self) -> None:
        p = Player(200, 200)
        p.invuln_timer = 0.0
        p.has_wingman = True
        lives_before = p.lives

        absorbed, dead = p.take_damage()
        self.assertTrue(absorbed)
        self.assertFalse(dead)
        self.assertFalse(p.has_wingman)
        self.assertEqual(p.lives, lives_before)
        self.assertTrue(p.is_invulnerable)

    def test_fcs_lock_and_homing_missile_steers_toward_target(self) -> None:
        p = Player(400, 400)
        rock = Asteroid(680, 240, ASTEROID_MIN_RADIUS * 2, variant="rocky")
        grp = pygame.sprite.Group(rock)

        p.acquire_fcs_lock(list(grp), lambda _n: None)
        self.assertEqual(p.fcs_targets, [rock])

        missiles = p.fire_fcs_salvo(list(grp), [], lambda _n: None)
        self.assertGreaterEqual(len(missiles), 2)
        self.assertEqual(p.fcs_targets, [])

        m = missiles[0]
        initial_dist = m.position.distance_to(rock.position)
        for _ in range(45):
            m.update(1 / 60)
        self.assertLess(m.position.distance_to(rock.position), initial_dist * 0.5)
        _ = HomingMissile


class TestAsteroidsAndEnemies(unittest.TestCase):
    def test_rocky_asteroid_splits_into_two_smaller_rocks(self) -> None:
        big = Asteroid(300, 300, ASTEROID_MIN_RADIUS * 3, variant="rocky")
        big.velocity = pygame.Vector2(50, 0)
        children = big.split()
        self.assertEqual(len(children), 2)
        for c in children:
            self.assertEqual(c.radius, ASTEROID_MIN_RADIUS * 2)
            self.assertGreater(c.velocity.length(), big.velocity.length())

        tiny = Asteroid(300, 300, ASTEROID_MIN_RADIUS, variant="rocky")
        self.assertEqual(tiny.split(), [])

    def test_armored_asteroid_stagger_doubles_damage(self) -> None:
        armored = Asteroid(400, 400, ASTEROID_MIN_RADIUS * 2, variant="armored")
        hp_start = armored.hp
        destroyed, staggered, direct = armored.take_hit(1, armored.max_impact)
        self.assertFalse(destroyed)
        self.assertTrue(staggered)
        self.assertFalse(direct)
        self.assertTrue(armored.is_staggered)
        self.assertEqual(armored.hp, hp_start - 1)

        # Next hit while staggered deals 2x damage
        _, _, direct_2 = armored.take_hit(1, 10.0)
        self.assertTrue(direct_2)
        self.assertEqual(armored.hp, hp_start - 3)

    def test_galaga_fighter_dive_and_boss_stagger(self) -> None:
        fighter = GalagaFighter(100, 100, pygame.Vector2(100, 100), subtype="viper")
        fighter.phase = "FORMATION"
        fighter.dive_cooldown = 0.01
        shots: list[tuple] = []
        fighter.update_ai(0.05, pygame.Vector2(640, 600), lambda x, y, v: shots.append((x, y, v)))
        self.assertEqual(fighter.phase, "DIVE")

        boss = BossCarrier(wave_num=3)
        boss.entering = False
        hp0 = boss.hp
        destroyed, staggered, _ = boss.take_hit(2, boss.max_impact)
        self.assertFalse(destroyed)
        self.assertTrue(staggered)
        self.assertTrue(boss.is_staggered)
        boss.take_hit(3, 10.0)
        self.assertEqual(boss.hp, hp0 - 2 - 6)


class TestHeadlessGameSimulation(unittest.TestCase):
    def test_full_game_lifecycle_headless(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            hs_path = os.path.join(tmpdir, "hs.json")
            game = Game(highscore_path=hs_path)
            surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

            self.assertEqual(game.state, "TITLE")
            game.render(surface)

            # Launch via ENTER key event
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
            self.assertEqual(game.state, "PLAYING")
            self.assertGreater(len(game.asteroids), 0)
            self.assertGreater(len(game.enemies), 0)

            # Run 180 frames + FCS lock & release + Quick Boost
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LSHIFT))
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_e))
            for _ in range(90):
                game.step(1 / 60)
            game.handle_event(pygame.event.Event(pygame.KEYUP, key=pygame.K_e))
            for _ in range(90):
                game.step(1 / 60)
            game.render(surface)

            # Pause & resume
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
            self.assertEqual(game.state, "PAUSED")
            game.render(surface)
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))
            self.assertEqual(game.state, "PLAYING")

            # Force coral shockwave & game over, then restart cleanly
            rock = Asteroid(game.player.position.x + 180, game.player.position.y, ASTEROID_MIN_RADIUS, variant="coral")
            game.asteroids.add(rock)
            game._destroy_asteroid(rock)
            self.assertGreater(game.score, 0)

            game.player.invuln_timer = 0.0
            game.player.boost_iframes = 0.0
            game.player.has_wingman = False
            game.player.lives = 1
            game._damage_player()
            self.assertEqual(game.state, "GAME_OVER")
            game.render(surface)
            self.assertTrue(os.path.exists(hs_path))

            # Restart cleanly via R
            game.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
            self.assertEqual(game.state, "PLAYING")
            self.assertEqual(game.score, 0)


if __name__ == "__main__":
    unittest.main()
