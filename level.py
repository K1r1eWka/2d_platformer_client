# Level layout, background loader, spawn positions, and platform visuals.

import random

import pygame

from config import (
    BACKGROUNDS_DIR,
    GROUND_H,
    PLAYER_W,
    TILE,
    TILESET_PATH,
    VIRTUAL_H,
    VIRTUAL_W,
)
from platforms import build_platforms_visuals, make_platform_rect


# ----------------------------------------------------------------------------
# Pick a starting X coordinate on the arena based on client_id.
# Spreads players across 6 slots so they do not spawn on top of each other.
# ----------------------------------------------------------------------------
def spawn_x(client_id):
    slots = 6
    index = sum(client_id.encode()) % slots
    return float(round(VIRTUAL_W / (slots + 1) * (index + 1) - PLAYER_W / 2))


# ----------------------------------------------------------------------------
# Build the level collision rectangles: full-width ground plus floating ledges.
# Positions and widths are given as fractions of the world size and snapped to
# the TILE grid so platform textures line up cleanly.
# ----------------------------------------------------------------------------
def build_platforms():
    ground = pygame.Rect(0, VIRTUAL_H - GROUND_H, VIRTUAL_W, GROUND_H)
    specs = [
        # Low ledges reachable directly from the ground
        dict(fx=0.06, fy=0.85, fw=0.18),
        dict(cx=0.50, fy=0.83, fw=0.22),
        dict(fx=0.76, fy=0.85, fw=0.18),
        # Mid-height bridges connecting the wings to the center
        dict(fx=0.21, fy=0.72, fw=0.16),
        dict(fx=0.63, fy=0.72, fw=0.16),
        # Upper side perches and a thicker central island
        dict(fx=0.04, fy=0.59, fw=0.14),
        dict(cx=0.50, fy=0.59, fw=0.24, tiles_high=2),
        dict(fx=0.82, fy=0.59, fw=0.14),
        # Top center platform
        dict(cx=0.50, fy=0.46, fw=0.14),
    ]
    floating = [
        make_platform_rect(VIRTUAL_W, VIRTUAL_H, tile_size=TILE, **spec)
        for spec in specs
    ]
    return [ground, *floating]


# ----------------------------------------------------------------------------
# Load the jungle tileset once and build pre-rendered surfaces for every
# platform rectangle returned by build_platforms().
# ----------------------------------------------------------------------------
def build_level_visuals(platforms):
    return build_platforms_visuals(platforms, TILESET_PATH, TILE)


# ----------------------------------------------------------------------------
# Pick a random PNG from assets/characters/backgrounds and scale it to fit
# the entire virtual world surface.
# ----------------------------------------------------------------------------
def load_background():
    path = random.choice(sorted(BACKGROUNDS_DIR.glob("*.png")))
    image = pygame.image.load(str(path)).convert()
    return pygame.transform.scale(image, (VIRTUAL_W, VIRTUAL_H))
