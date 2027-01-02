# Level layout, background loader, spawn positions, and platform visuals.

import random

import pygame

from config import (
    BACKGROUNDS_DIR,
    GROUND_H,
    PLAYER_H,
    PLAYER_W,
    TILE,
    TILESET_PATH,
    VIRTUAL_H,
    VIRTUAL_W,
)
from platforms import build_platforms_visuals, make_platform_rect
from weapons import WeaponPickup

# How far from the sides of the world the first two players appear
SPAWN_MARGIN = VIRTUAL_W // 7


# ----------------------------------------------------------------------------
# Where players appear, in the order they take places: on the left, on the
# right, and in the middle of the biggest platform.
# ----------------------------------------------------------------------------
def spawn_points(platforms):
    ground, *floating = platforms
    biggest = max(floating, key=lambda platform: platform.width)
    places = [
        (SPAWN_MARGIN, ground),
        (VIRTUAL_W - SPAWN_MARGIN, ground),
        (biggest.centerx, biggest),
    ]
    return [
        (center_x - PLAYER_W // 2, platform.top - PLAYER_H)
        for center_x, platform in places
    ]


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


# ----------------------------------------------------------------------------
# Place starting weapon pickups on the arena platforms (fire_wand on left,
# green_wand on right, both easy to reach from the ground).
# ----------------------------------------------------------------------------
def build_weapon_pickups(platforms):
    left_low = platforms[1]
    right_low = platforms[3]
    return [
        WeaponPickup("fire_wand", left_low.centerx, left_low.top - 22),
        WeaponPickup("green_wand", right_low.centerx, right_low.top - 22),
    ]
