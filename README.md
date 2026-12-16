# RAVEN // GALAGA-DRIFT

A vector arcade mashup of **Armored Core VI**, **Galaga**, and **Asteroids** built in Python & Pygame with zero external asset files—every ship, asteroid, shockwave, HUD bracket, and retro synth sound effect is generated procedurally in code.

## Signature Mechanics

- **Armored Core Movement & EN Gauge:** Newtonian thrust with inertia, toroidal screen wrap, and a rechargeable **EN gauge** (`0–100`). Drain it completely and you'll briefly **Overheat** before regenerating.
- **Quick Boost (`Shift`):** Burn EN for an explosive directional dash leaving glowing cyan afterimages and brief **invulnerability frames** to slip through bullets and asteroid clusters.
- **FCS Multi-Lock Shoulder Missiles (`E`):** Hold `E` to sweep-lock up to **6 hostiles** (`LCK-01`..`LCK-06`) or tap `E` for an instant auto-sweep, then release to fire an arcing **Itano Circus** salvo of homing missiles.
- **ACS Impact & Stagger (`DIRECT HIT! 2X`):** Heavy **Armored (Amber)** asteroids and the **Balteus-Class Carrier** boss carry an **ACS Strain gauge**. Fill it with cannon fire and missiles to stagger them for 3+ seconds and deal **2x Direct Hit** damage.
- **Galaga Squadrons & Wingman Drone:** **Wasp** scouts and **Viper** interceptors swoop into rhythmic upper formations, weave, and break into dive-attack arcs. Grab a **Wingman** pickup (or destroy the Carrier) to deploy a green escort drone that fires parallel shots and sacrifices itself to absorb one lethal hit.
- **Volatile Coral Asteroids & Power-Ups:** Shatter **Coral** crystals to trigger chain-damaging shockwaves and drop pickups (`WINGMAN`, `SPREAD` cannon, `OVERDRIVE`, `REPAIR`).
- **Near-Miss Graze & Chain Multiplier:** Skimming past asteroids without colliding triggers **NEAR MISS** bonuses and keeps your **Chain x1–x12** multiplier climbing.
- **Procedural Synth Audio:** Pure-Python synthesized laser, lock-on chime, missile salvo, quick boost, stagger gong, and explosion SFX (toggle with `M`).

## Controls

| Key | Action |
|---|---|
| `W` / `Up` | Main Thrusters |
| `S` / `Down` | Retro-Brake |
| `A` / `D` or `Left` / `Right` | Turn |
| `Space` | Fire Plasma Cannon (Launch from Title) |
| `Shift` | Armored Core Quick Boost (i-frames) |
| `E` (Tap or Hold) | FCS Multi-Lock Shoulder Missile Pod |
| `P` / `Esc` | Pause / Resume |
| `R` / `Enter` | Instant Relaunch on Game Over |
| `M` | Mute / Unmute Synth Audio |

## Requirements & Running

- Python `>= 3.13`
- `pygame == 2.6.1`
- Recommended: [`uv`](https://docs.astral.sh/uv/)

```bash
uv sync
uv run main.py
```

## Running Tests

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy uv run python -m unittest discover -s tests -v
```
