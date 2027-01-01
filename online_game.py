# Run: python online_game.py <client_id> [room_id] [pink|owlet|dude]

import sys

import pygame

from characters import CHARACTER_TYPES
from config import (
    FIELD,
    FPS,
    GROUND_H,
    PLAYER_H,
    PLAYER_W,
    SERVER,
    VIRTUAL_H,
    VIRTUAL_W,
)
from cursor import GameCursor
from debug_overlay import DebugOverlay
from level import build_level_visuals, build_platforms, load_background, spawn_x
from network import NetworkClient
from player import Player
from screen_presenter import fit_to_screen, make_screen, physics_for, present


# ----------------------------------------------------------------------------
# Read launch arguments, connect to the server, set up the window, player,
# level, cursor, and debug overlay, then run the main game loop.
# ----------------------------------------------------------------------------
def main_online():
    # Read player name, room name, and character choice from command-line args
    client_id = sys.argv[1] if len(sys.argv) > 1 else input("client_id: ").strip()
    room_id = sys.argv[2] if len(sys.argv) > 2 else "room1"
    character_id = sys.argv[3] if len(sys.argv) > 3 else "pink"
    if character_id not in CHARACTER_TYPES:
        choices = ", ".join(sorted(CHARACTER_TYPES))
        raise SystemExit(f"Unknown character '{character_id}'. Choose: {choices}")

    # Connect to the server and announce our FIELD preset
    net = NetworkClient(SERVER, room_id, client_id)
    debug = DebugOverlay(enabled=True, show_hitboxes=False)
    net.announce_field(FIELD, debug=debug)

    # Initialize Pygame, create the window, virtual world canvas, and cursor
    pygame.init()
    fullscreen = False
    screen = make_screen(fullscreen)
    cursor = GameCursor()
    speed, gravity, jump = physics_for(screen)
    world = pygame.Surface((VIRTUAL_W, VIRTUAL_H))
    clock = pygame.time.Clock()

    # Load background (after make_screen so .convert() works), level, and player
    background = load_background()
    platforms = build_platforms()
    platform_visuals = build_level_visuals(platforms)
    player = Player(
        client_id=client_id,
        character_id=character_id,
        x=spawn_x(client_id),
        y=float(VIRTUAL_H - GROUND_H - PLAYER_H),
        width=PLAYER_W,
        height=PLAYER_H,
    )
    pygame.display.set_caption(
        f"platformer — {client_id} ({player.character.DISPLAY_NAME})"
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
                net.announce_field(FIELD, debug=debug)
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
        # then scale the world to the window and draw the panel + '+' cursor on top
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
                "client_id": client_id,
                "room_id": room_id,
                "character": character_id,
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


if __name__ == "__main__":
    main_online()
