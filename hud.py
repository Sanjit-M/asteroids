import math
import pygame
from constants import (
    COLOR_AMBER,
    COLOR_BG,
    COLOR_CORAL,
    COLOR_CYAN,
    COLOR_DIM,
    COLOR_EMERALD,
    COLOR_HULL,
    COLOR_STAGGER,
    COMBO_DECAY_TIME,
    EN_MAX,
    FCS_MAX_LOCKS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)


class TacticalHUD:
    """Armored Core x Arcade vector HUD, FCS lock reticles & state overlays."""

    def __init__(self) -> None:
        self.font_xs = pygame.font.SysFont("menlo,consolas,monospace", 13)
        self.font_sm = pygame.font.SysFont("menlo,consolas,monospace", 16, bold=True)
        self.font_md = pygame.font.SysFont("menlo,consolas,monospace", 24, bold=True)
        self.font_lg = pygame.font.SysFont("menlo,consolas,monospace", 44, bold=True)

    def draw_fcs_locks(
        self,
        screen: pygame.Surface,
        targets: list,
        time_now: float,
        offset: tuple[int, int] = (0, 0),
    ) -> None:
        ox, oy = offset
        for idx, tgt in enumerate(targets):
            if not tgt.alive():
                continue
            cx = tgt.position.x + ox
            cy = tgt.position.y + oy
            r = tgt.radius + 10
            rot = time_now * 90.0 + idx * 30.0
            pts = []
            for k in range(4):
                a = math.radians(rot + k * 90.0)
                pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
            pygame.draw.polygon(screen, COLOR_CYAN, pts, width=2)
            tag = self.font_xs.render(f"LCK-0{idx + 1}", True, COLOR_CYAN)
            screen.blit(tag, (int(cx + r * 0.7), int(cy - r - 6)))

    def draw_gameplay_hud(
        self,
        screen: pygame.Surface,
        player,
        score: int,
        high_score: int,
        wave: int,
        combo: int,
        combo_timer: float,
        muted: bool,
        boss=None,
        wave_banner: str = "",
        wave_banner_timer: float = 0.0,
    ) -> None:
        self._draw_corner_brackets(screen)

        # Top-Left: Score, High Score, Wave & Combo
        score_s = self.font_md.render(f"{score:07d}", True, COLOR_HULL)
        hi_s = self.font_xs.render(f"HI {high_score:07d}   WAVE {wave:02d}", True, COLOR_AMBER)
        screen.blit(score_s, (26, 20))
        screen.blit(hi_s, (28, 48))

        if combo > 1:
            combo_s = self.font_sm.render(f"CHAIN x{combo}", True, COLOR_STAGGER)
            screen.blit(combo_s, (28, 70))
            bar_w = 110
            ratio = max(0.0, min(1.0, combo_timer / COMBO_DECAY_TIME))
            pygame.draw.rect(screen, (32, 38, 52), (28, 92, bar_w, 4))
            pygame.draw.rect(screen, COLOR_STAGGER, (28, 92, int(bar_w * ratio), 4))

        # Top-Right: Hull lives, Wingman, Active PowerUp, Mute
        lives_lbl = self.font_xs.render("AP / HULL", True, COLOR_DIM)
        screen.blit(lives_lbl, (SCREEN_WIDTH - 190, 20))
        for i in range(max(0, player.lives)):
            lx = SCREEN_WIDTH - 180 + i * 26
            ly = 44
            pts = [(lx, ly - 8), (lx - 7, ly + 6), (lx + 7, ly + 6)]
            pygame.draw.polygon(screen, COLOR_CYAN, pts, width=2)

        badge_y = 66
        if player.has_wingman:
            w_txt = self.font_xs.render("[WINGMAN ACTIVE]", True, COLOR_EMERALD)
            screen.blit(w_txt, (SCREEN_WIDTH - 190, badge_y))
            badge_y += 18
        if player.spread_timer > 0:
            s_txt = self.font_xs.render(f"SPREAD {player.spread_timer:4.1f}s", True, COLOR_AMBER)
            screen.blit(s_txt, (SCREEN_WIDTH - 190, badge_y))
            badge_y += 18
        if player.overdrive_timer > 0:
            o_txt = self.font_xs.render(f"OVERDRIVE {player.overdrive_timer:4.1f}s", True, COLOR_CORAL)
            screen.blit(o_txt, (SCREEN_WIDTH - 190, badge_y))
            badge_y += 18

        mute_txt = self.font_xs.render("[M] SFX: OFF" if muted else "[M] SFX: ON", True, COLOR_DIM)
        screen.blit(mute_txt, (SCREEN_WIDTH - 190, SCREEN_HEIGHT - 32))

        # Top-Center: Balteus-Class Carrier Boss Telemetry
        if boss is not None and boss.alive():
            bw = 440
            bx = SCREEN_WIDTH // 2 - bw // 2
            title = self.font_sm.render("BALTEUS-CLASS CARRIER", True, COLOR_CORAL)
            screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 22)))

            hp_ratio = max(0.0, min(1.0, boss.hp / boss.max_hp))
            pygame.draw.rect(screen, (36, 20, 26), (bx, 36, bw, 10))
            pygame.draw.rect(screen, COLOR_CORAL, (bx, 36, int(bw * hp_ratio), 10))
            pygame.draw.rect(screen, COLOR_HULL, (bx, 36, bw, 10), 1)

            acs_ratio = max(0.0, min(1.0, boss.impact / boss.max_impact))
            acs_col = COLOR_CORAL if boss.is_staggered else COLOR_STAGGER
            pygame.draw.rect(screen, (36, 32, 20), (bx, 50, bw, 6))
            pygame.draw.rect(screen, acs_col, (bx, 50, int(bw * acs_ratio), 6))
            if boss.is_staggered:
                st_lbl = self.font_xs.render("ACS STAGGERED // DIRECT HIT 2X", True, COLOR_STAGGER)
                screen.blit(st_lbl, st_lbl.get_rect(center=(SCREEN_WIDTH // 2, 68)))

        # Bottom-Center: AC6 EN Gauge + Boost + FCS Multi-Lock Pips
        en_w = 280
        en_x = SCREEN_WIDTH // 2 - en_w // 2
        en_y = SCREEN_HEIGHT - 38
        en_ratio = max(0.0, min(1.0, player.en / EN_MAX))
        en_col = COLOR_CORAL if player.is_overheated else (COLOR_AMBER if en_ratio < 0.3 else COLOR_CYAN)
        pygame.draw.rect(screen, (20, 28, 40), (en_x, en_y, en_w, 10))
        pygame.draw.rect(screen, en_col, (en_x, en_y, int(en_w * en_ratio), 10))
        pygame.draw.rect(screen, COLOR_DIM, (en_x, en_y, en_w, 10), 1)

        en_label = "EN OVERHEAT" if player.is_overheated else f"EN {int(player.en):03d}"
        en_surf = self.font_xs.render(en_label, True, en_col)
        screen.blit(en_surf, (en_x, en_y - 18))

        boost_ready = player.boost_cooldown <= 0 and not player.is_overheated
        boost_surf = self.font_xs.render("QB [SHIFT]", True, COLOR_CYAN if boost_ready else COLOR_DIM)
        screen.blit(boost_surf, (en_x + en_w - 82, en_y - 18))

        # FCS Multi-Lock Pips
        fcs_x = en_x + en_w + 20
        fcs_lbl = self.font_xs.render(
            f"FCS [E] {len(player.fcs_targets)}/{FCS_MAX_LOCKS}",
            True,
            COLOR_CYAN if player.fcs_cooldown <= 0 else COLOR_DIM,
        )
        screen.blit(fcs_lbl, (fcs_x, en_y - 18))
        for i in range(FCS_MAX_LOCKS):
            px = fcs_x + i * 16
            filled = i < len(player.fcs_targets)
            col = COLOR_CYAN if filled else (34, 46, 66)
            pygame.draw.rect(screen, col, (px, en_y, 12, 10))

        # Wave announcement banner
        if wave_banner_timer > 0 and wave_banner:
            col = COLOR_CORAL if "BALTEUS" in wave_banner else COLOR_CYAN
            b_surf = self.font_md.render(wave_banner, True, col)
            screen.blit(b_surf, b_surf.get_rect(center=(SCREEN_WIDTH // 2, 155)))

    @staticmethod
    def _draw_corner_brackets(screen: pygame.Surface) -> None:
        m = 12
        l = 22
        c = (38, 52, 74)
        for x, y, dx, dy in [
            (m, m, 1, 1),
            (SCREEN_WIDTH - m, m, -1, 1),
            (m, SCREEN_HEIGHT - m, 1, -1),
            (SCREEN_WIDTH - m, SCREEN_HEIGHT - m, -1, -1),
        ]:
            pygame.draw.line(screen, c, (x, y), (x + dx * l, y), 2)
            pygame.draw.line(screen, c, (x, y), (x, y + dy * l), 2)

    def draw_title_overlay(self, screen: pygame.Surface, high_score: int) -> None:
        title = self.font_lg.render("RAVEN // GALAGA-DRIFT", True, COLOR_HULL)
        sub = self.font_sm.render("ARMORED CORE x GALAGA x VECTOR ASTEROIDS", True, COLOR_CYAN)
        screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 195)))
        screen.blit(sub, sub.get_rect(center=(SCREEN_WIDTH // 2, 245)))

        lines = [
            ("W / S / A / D  (or Arrows)", "Newtonian Thrust, Retro-Brake & Turn"),
            ("SPACE", "Plasma Cannon (Hold for Auto-Fire)"),
            ("SHIFT", "Armored Core Quick Boost (i-Frames + Afterimages)"),
            ("E  (Tap or Hold)", "FCS Multi-Lock Shoulder Missiles (Up to 6 Locks)"),
            ("P / ESC   |   M", "Pause Sortie   |   Toggle Synth Audio"),
        ]
        y = 310
        for key_txt, desc_txt in lines:
            ks = self.font_sm.render(key_txt, True, COLOR_AMBER)
            ds = self.font_sm.render(desc_txt, True, COLOR_HULL)
            screen.blit(ks, (SCREEN_WIDTH // 2 - 310, y))
            screen.blit(ds, (SCREEN_WIDTH // 2 - 20, y))
            y += 32

        hi = self.font_sm.render(f"RECORD SCORE: {high_score:07d}", True, COLOR_STAGGER)
        prompt = self.font_md.render("PRESS ENTER OR SPACE TO LAUNCH SORTIE", True, COLOR_EMERALD)
        screen.blit(hi, hi.get_rect(center=(SCREEN_WIDTH // 2, 505)))
        screen.blit(prompt, prompt.get_rect(center=(SCREEN_WIDTH // 2, 560)))

    def draw_pause_overlay(self, screen: pygame.Surface) -> None:
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((5, 7, 12, 175))
        screen.blit(dim, (0, 0))
        t = self.font_lg.render("SORTIE PAUSED", True, COLOR_CYAN)
        s = self.font_sm.render("PRESS P OR ESC TO RESUME  |  R TO RESTART", True, COLOR_HULL)
        screen.blit(t, t.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 24)))
        screen.blit(s, s.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 28)))

    def draw_game_over_overlay(
        self,
        screen: pygame.Surface,
        score: int,
        high_score: int,
        wave: int,
        max_combo: int,
        accuracy: float,
    ) -> None:
        dim = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((10, 4, 8, 190))
        screen.blit(dim, (0, 0))

        t = self.font_lg.render("AC DESTROYED // SIGNAL LOST", True, COLOR_CORAL)
        screen.blit(t, t.get_rect(center=(SCREEN_WIDTH // 2, 220)))

        stats = [
            f"FINAL SCORE    {score:07d}",
            f"HIGH SCORE     {high_score:07d}",
            f"WAVE REACHED   {wave:02d}",
            f"MAX CHAIN      x{max_combo}",
            f"ACCURACY       {accuracy:.1f}%",
        ]
        y = 295
        for line in stats:
            s = self.font_md.render(line, True, COLOR_HULL if "HIGH" not in line else COLOR_STAGGER)
            screen.blit(s, s.get_rect(center=(SCREEN_WIDTH // 2, y)))
            y += 38

        prompt = self.font_md.render("PRESS R OR ENTER TO RELAUNCH", True, COLOR_EMERALD)
        screen.blit(prompt, prompt.get_rect(center=(SCREEN_WIDTH // 2, 530)))
        _ = COLOR_BG
