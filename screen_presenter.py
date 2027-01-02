# Window creation, scaling between virtual world and real screen, and physics scaling.

import pygame

from config import (
    BASE_GRAVITY,
    BASE_JUMP,
    BASE_SPEED,
    VIRTUAL_H,
    VIRTUAL_W,
    WINDOW_SCALE,
)


# ----------------------------------------------------------------------------
# Return the user's monitor resolution as (width, height).
# ----------------------------------------------------------------------------
def desktop_size():
    try:
        return pygame.display.get_desktop_sizes()[0]
    except Exception:
        info = pygame.display.Info()
        return info.current_w, info.current_h


# ----------------------------------------------------------------------------
# Create the real OS window: full monitor size in fullscreen mode, or a
# scaled window capped at 90% of the desktop so it always fits on screen.
# ----------------------------------------------------------------------------
def make_screen(fullscreen):
    desk_w, desk_h = desktop_size()

    if fullscreen:
        return pygame.display.set_mode((desk_w, desk_h))

    width = min(int(VIRTUAL_W * WINDOW_SCALE), int(desk_w * 0.9))
    height = min(int(VIRTUAL_H * WINDOW_SCALE), int(desk_h * 0.9))
    return pygame.display.set_mode((width, height))


# ----------------------------------------------------------------------------
# Scale movement speed, gravity, and jump strength to match window height
# so movement feels consistent across different screen sizes.
# ----------------------------------------------------------------------------
def physics_for(screen):
    scale = screen.get_height() / 270
    return BASE_SPEED * scale, BASE_GRAVITY * scale, BASE_JUMP * scale


# ----------------------------------------------------------------------------
# Pick the largest size that fits the window while keeping aspect ratio.
# Returns (fitted_width, fitted_height, scale_label).
# ----------------------------------------------------------------------------
def fit_to_screen(screen, virtual_w, virtual_h):
    screen_w, screen_h = screen.get_size()
    factor = min(screen_w / virtual_w, screen_h / virtual_h)
    return int(virtual_w * factor), int(virtual_h * factor), f"x{factor:.2f}"


# ----------------------------------------------------------------------------
# Part of the screen covered by the world; the rest is black bars.
# ----------------------------------------------------------------------------
def world_area(screen, world):
    screen_w, screen_h = screen.get_size()
    width, height, _ = fit_to_screen(screen, *world.get_size())
    return pygame.Rect(
        (screen_w - width) // 2, (screen_h - height) // 2, width, height
    )


# ----------------------------------------------------------------------------
# Convert a mouse position on the real screen into virtual world coordinates,
# accounting for aspect-ratio scaling and centered black bars.
# ----------------------------------------------------------------------------
def screen_to_world(screen, world, pos):
    area = world_area(screen, world)
    virtual_w, virtual_h = world.get_size()
    wx = (pos[0] - area.x) * virtual_w / area.width
    wy = (pos[1] - area.y) * virtual_h / area.height
    return wx, wy


# ----------------------------------------------------------------------------
# The opposite of screen_to_world.
# ----------------------------------------------------------------------------
def world_to_screen(screen, world, pos):
    area = world_area(screen, world)
    virtual_w, virtual_h = world.get_size()
    sx = pos[0] * area.width / virtual_w + area.x
    sy = pos[1] * area.height / virtual_h + area.y
    return sx, sy


# ----------------------------------------------------------------------------
# Stretch the virtual world onto the real screen, center it, draw any
# screen-space overlay (debug panel, cursor), and flip the display buffer.
# ----------------------------------------------------------------------------
def present(screen, world, overlay=None):
    area = world_area(screen, world)
    screen.fill((0, 0, 0))
    screen.blit(pygame.transform.scale(world, area.size), area)
    if overlay is not None:
        overlay(screen)
    pygame.display.flip()
