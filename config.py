# Central configuration: environment variables, field presets, and physics constants.

import os
from pathlib import Path


# ============================================================================
# Paths & environment
# ============================================================================

ROOT_DIR = Path(__file__).resolve().parent
BACKGROUNDS_DIR = ROOT_DIR / "assets" / "characters" / "backgrounds"
TILESET_PATH = str(ROOT_DIR / "assets" / "tilesets" / "jungle_tileset_16x16.png")
WEAPONS_DIR = ROOT_DIR / "assets" / "weapons"
CLOUDS_DIR = ROOT_DIR / "assets" / "clouds"

# ----------------------------------------------------------------------------
# Read simple KEY=VALUE lines from a .env file and store them in os.environ.
# Variables already set in the terminal are kept and not overwritten.
# ----------------------------------------------------------------------------
def load_env(path):
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_env(ROOT_DIR / ".env")
SERVER = os.getenv("PLATFORMER_SERVER", "ws://127.0.0.1:8000").rstrip("/")


# ============================================================================
# Virtual world resolution & gameplay constants
# ============================================================================

# Virtual resolution presets (must match across all clients in a room)
FIELDS = {
    "180p": (320, 180),
    "270p": (480, 270),
    "360p": (640, 360),
    "540p": (960, 540),
    "720p": (1280, 720),
    "fhd": (1920, 1080),
}
# FIELD = "180p"
# FIELD = "270p"
# FIELD = "360p"
# FIELD = "540p"
# FIELD = "720p"
FIELD = "fhd"
VIRTUAL_W, VIRTUAL_H = FIELDS[FIELD]

TILE = 16
PLAYER_W, PLAYER_H = 24, 32
GROUND_H = 2 * TILE

# Players in one room; each of them has their own character and their own place
# in spawn_points() of level.py
MAX_PLAYERS = 3
MAX_HP = 100
MAX_LIVES = 3
ATTACK_DAMAGE = 20
ATTACK_RANGE = 32
ATTACK_COOLDOWN = 0.45
RESPAWN_INVULNERABILITY = 5.0
INVULNERABILITY_AFTER_ACTION = 0.5

# The game is tuned for a world 270 pixels high and scaled to the real one. The
# window does not matter, so everyone in a room runs and jumps the same way.
WORLD_SCALE = VIRTUAL_H / 270
SPEED = 2.0 * WORLD_SCALE
GRAVITY = 0.45 * WORLD_SCALE
JUMP = -7.0 * WORLD_SCALE
# A faster player could fly through a thin platform between two frames
MAX_FALL_SPEED = 10 * WORLD_SCALE
FPS = 60
WINDOW_SCALE = 2


# ============================================================================
# Interface: font size and colors that match the jungle tileset
# ============================================================================

NICKNAME_FONT_SIZE = 22

# From the head of a character to the middle of the label, in window pixels
HEALTH_BAR_DISTANCE = 5
NICKNAME_DISTANCE = 18

GRASS = (128, 216, 24)
DARK_GRASS = (16, 120, 40)
LIGHT_DIRT = (96, 72, 48)
DIRT = (56, 40, 24)
DARK_DIRT = (32, 16, 8)
CREAM = (255, 244, 214)
RED = (255, 120, 100)
