# Run: python online_game.py <client_id> [room_id]

import sys

import pygame

from characters import CHARACTER_TYPES
from config import (
    FIELD,
    FPS,
    NICKNAME_FONT_SIZE,
    PLAYER_H,
    PLAYER_W,
    SERVER,
    VIRTUAL_H,
    VIRTUAL_W,
)
from cursor import GameCursor
from debug_overlay import DebugOverlay
from level import (
    build_level_visuals,
    build_platforms,
    load_background,
    spawn_points,
)
from network import NetworkClient
from player import Player
from screen_presenter import (
    fit_to_screen,
    make_screen,
    physics_for,
    present,
    world_to_screen,
)
from text import draw_outlined_text


# ----------------------------------------------------------------------------
# Console launch: read the arguments, connect to the server, start the game.
# ----------------------------------------------------------------------------
def main_online():
    client_id = sys.argv[1] if len(sys.argv) > 1 else input("client_id: ").strip()
    room_id = sys.argv[2] if len(sys.argv) > 2 else "room1"
    run_game(NetworkClient(SERVER, room_id, client_id))


# ----------------------------------------------------------------------------
# Set up the window, player, level, cursor, and debug overlay for an open
# server connection, then run the main game loop until the player quits.
# ----------------------------------------------------------------------------
def run_game(net):
    debug = DebugOverlay(enabled=True, show_hitboxes=False)

    # Initialize Pygame, create the window, virtual world canvas, and cursor
    pygame.init()
    fullscreen = False
    screen = make_screen(fullscreen)
    cursor = GameCursor()
    speed, gravity, jump = physics_for(screen)
    world = pygame.Surface((VIRTUAL_W, VIRTUAL_H))
    nickname_font = pygame.font.Font(None, NICKNAME_FONT_SIZE)
    clock = pygame.time.Clock()

    # Load background (after make_screen so .convert() works), level, and player
    background = load_background()
    platforms = build_platforms()
    platform_visuals = build_level_visuals(platforms)
    x, y = spawn_points(platforms)[net.place]
    player = Player(
        client_id=net.client_id,
        character_id=net.character_id,
        x=x,
        y=y,
        width=PLAYER_W,
        height=PLAYER_H,
    )
    pygame.display.set_caption(
        f"platformer — {net.client_id} ({player.character.DISPLAY_NAME})"
    )

    # Other players currently in the room: client_id -> Player
    others = {}
    running = True

    # ========================================================================
    # Main game loop (runs once every frame until the player closes the game)
    # ========================================================================
    while running:
        # Limit frame rate to FPS and compute seconds passed since last frame
        dt = clock.tick(FPS) / 1000.0

        # Handle window events, hotkeys, jumping, hit animation, and mouse attack
        for event in pygame.event.get():
            if debug.handle_event(event):
                continue
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_f:
                    fullscreen = not fullscreen
                    screen = make_screen(fullscreen)
                    speed, gravity, jump = physics_for(screen)
                elif event.key == pygame.K_SPACE:
                    player.jump(jump)
                elif event.key == pygame.K_h:
                    player.trigger_action("hit")
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                player.trigger_action("attack")

        # Read held movement keys (A/D), move player, resolve collisions,
        # turn toward the mouse cursor, and advance the character animation
        keys = pygame.key.get_pressed()
        dx = 0.0
        if keys[pygame.K_a]:
            dx -= speed
        if keys[pygame.K_d]:
            dx += speed

        cursor_x = (
            cursor.world_pos(screen, world)[0] if pygame.mouse.get_focused() else None
        )
        player.update_physics(dx, gravity, platforms, VIRTUAL_W)
        player.update_facing(cursor_x)
        player.update_animation(dt)

        # Process all network messages received since the last frame
        for msg in net.drain_messages(debug=debug):
            kind = msg.get("type")
            who = msg.get("client_id", "?")

            if kind == "move":
                # Create a Player object the first time we see a new player
                if who not in others:
                    other_character_id = msg.get("character", "pink")
                    if other_character_id not in CHARACTER_TYPES:
                        print(
                            f"Ignoring {who}: unsupported character "
                            f"'{other_character_id}'"
                        )
                        continue
                    others[who] = Player(
                        client_id=who,
                        character_id=other_character_id,
                        x=msg["x"],
                        y=msg["y"],
                        width=PLAYER_W,
                        height=PLAYER_H,
                    )
                other = others[who]
                other.x = float(msg["x"])
                other.y = float(msg["y"])
                other.state = msg.get("state", "idle")
                other.character.set_state(other.state)
                other.facing = msg.get("facing", "right")
            elif kind == "player_joined":
                # Force resending our current state so the newcomer sees us
                net.reset_snapshot()
            elif kind == "player_left":
                others.pop(who, None)

        # Draw the game world in order: background, platforms, other players,
        # local player, and optional world-space hitboxes (toggled with F4)
        world.blit(background, (0, 0))

        for platform_visual in platform_visuals:
            platform_visual.draw(world)

        for other in others.values():
            other.character.update(dt)
            other.draw(world)

        player.draw(world)

        debug.draw_world_guides(
            world,
            platforms,
            player.rect,
            player.on_ground,
            player.facing,
            player.dx,
            player.vy,
            [(who, other.rect) for who, other in others.items()],
        )

        # Collect stats for the debug panel (only when F3 overlay is visible),
        # then scale the world to the window and draw the overlays on top
        debug_data = None
        if debug.enabled:
            win_w, win_h = screen.get_size()
            scale_label = fit_to_screen(screen, VIRTUAL_W, VIRTUAL_H)[2]
            debug_data = {
                "fps": clock.get_fps(),
                "dt_ms": dt * 1000.0,
                "field": FIELD,
                "virtual_size": f"{VIRTUAL_W}x{VIRTUAL_H}",
                "window_size": f"{win_w}x{win_h}",
                "scale": scale_label,
                "fullscreen": fullscreen,
                "players": len(others) + 1,
                "client_id": net.client_id,
                "room_id": net.room_id,
                "character": net.character_id,
                "server": SERVER,
                "remote_addr": net.remote_addr,
                "connected": net.connected,
                "x": player.x,
                "y": player.y,
                "dx": player.dx,
                "vy": player.vy,
                "state": player.state,
                "facing": player.facing,
                "on_ground": player.on_ground,
                "action_state": player.action_state,
                "action_remaining": player.action_remaining,
                "speed": speed,
                "gravity": gravity,
                "jump": jump,
            }

        def draw_overlays(surf):
            draw_nicknames(surf, world, nickname_font, [*others.values(), player])
            if debug_data is not None:
                debug.draw(surf, debug_data)
            cursor.draw(surf)

        present(screen, world, overlay=draw_overlays)

        # Send our current state to the server only when something changed
        net.send_state_if_changed(player, debug=debug)

    # Restore the OS cursor, shut down Pygame, and close the server connection
    cursor.restore()
    pygame.quit()
    net.close()


# ----------------------------------------------------------------------------
# Write nicknames above the characters. They are drawn on the screen, not in
# the world, because scaling the world would break the letters.
# ----------------------------------------------------------------------------
def draw_nicknames(screen, world, font, players):
    for player in players:
        above_head = world_to_screen(screen, world, player.sprite_rect.midtop)
        draw_outlined_text(screen, font, player.client_id, midbottom=above_head)


if __name__ == "__main__":
    main_online()
