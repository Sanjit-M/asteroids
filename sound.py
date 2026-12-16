import array
import math
import random
import pygame


class SoundBank:
    """Zero-asset procedural retro-mecha synth SFX using pure Python PCM."""

    SAMPLE_RATE = 22050

    def __init__(self) -> None:
        self.muted = False
        self.enabled = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._init_mixer()

    def _init_mixer(self) -> None:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(
                    frequency=self.SAMPLE_RATE,
                    size=-16,
                    channels=1,
                    buffer=512,
                )
            self._build_bank()
            self.enabled = True
        except pygame.error:
            self.enabled = False

    def _synth(
        self,
        duration: float,
        freq_start: float,
        freq_end: float,
        wave: str = "square",
        volume: float = 0.25,
        noise_mix: float = 0.0,
    ) -> pygame.mixer.Sound:
        n_samples = max(1, int(self.SAMPLE_RATE * duration))
        buf = array.array("h")
        phase = 0.0
        for i in range(n_samples):
            t = i / n_samples
            freq = freq_start + (freq_end - freq_start) * t
            phase += 2.0 * math.pi * freq / self.SAMPLE_RATE
            env = (1.0 - t) ** 1.4
            if wave == "square":
                val = 1.0 if math.sin(phase) >= 0 else -1.0
            elif wave == "saw":
                val = 2.0 * ((phase / (2.0 * math.pi)) % 1.0) - 1.0
            else:
                val = math.sin(phase)
            if noise_mix > 0.0:
                val = val * (1.0 - noise_mix) + random.uniform(-1.0, 1.0) * noise_mix
            sample = int(max(-32767, min(32767, val * env * volume * 32767)))
            buf.append(sample)
        return pygame.mixer.Sound(buffer=buf)

    def _build_bank(self) -> None:
        self._sounds = {
            "shoot": self._synth(0.08, 920, 280, wave="square", volume=0.14),
            "fcs_lock": self._synth(0.055, 1180, 1520, wave="sine", volume=0.16),
            "missile_launch": self._synth(0.20, 460, 140, wave="saw", volume=0.22, noise_mix=0.35),
            "quick_boost": self._synth(0.16, 280, 95, wave="saw", volume=0.24, noise_mix=0.55),
            "explosion_small": self._synth(0.18, 220, 55, wave="saw", volume=0.24, noise_mix=0.75),
            "explosion_big": self._synth(0.42, 160, 36, wave="saw", volume=0.30, noise_mix=0.85),
            "stagger_break": self._synth(0.32, 680, 210, wave="square", volume=0.28, noise_mix=0.15),
            "near_miss": self._synth(0.10, 620, 1080, wave="sine", volume=0.18),
            "powerup": self._synth(0.22, 520, 1240, wave="sine", volume=0.22),
            "boss_warning": self._synth(0.48, 360, 180, wave="saw", volume=0.26, noise_mix=0.1),
            "player_hit": self._synth(0.28, 300, 70, wave="square", volume=0.28, noise_mix=0.5),
            "game_over": self._synth(0.60, 240, 60, wave="saw", volume=0.28),
        }

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted

    def play(self, name: str) -> None:
        if not self.enabled or self.muted:
            return
        snd = self._sounds.get(name)
        if snd is not None:
            snd.play()
