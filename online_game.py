# Run: python online_game.py <client_id> [room_id]

import random
import sys

import pygame

from characters import CHARACTER_TYPES
from config import (
    ATTACK_DAMAGE,
    FIELD,
    FPS,
    GRAVITY,
    HEALTH_BAR_DISTANCE,
    JUMP,
    MAX_HP,
    MAX_LIVES,
    NICKNAME_DISTANCE,
    NICKNAME_FONT_SIZE,
    PLAYER_H,
    PLAYER_W,
    SERVER,
    SPEED,
    VIRTUAL_H,
    VIRTUAL_W,
)
from cursor import GameCursor
from debug_overlay import DebugOverlay
from hud import WeaponHUD
from events.event import Event
from level import (
    build_clouds,
    build_level_visuals,
    build_platforms,
    build_weapon_pickups,
    hanging_points,
    load_background,
    spawn_points,
)
from network import NetworkClient
from player import Player
from projectiles import ImpactFlash
from screen_presenter import (
    fit_to_screen,
    make_screen,
    present,
    world_to_screen,
)
from text import draw_outlined_text
from weapons import WeaponPickup, create_weapon


# ----------------------------------------------------------------------------
# Console launch: read the arguments, connect to the server, start the game.
# ----------------------------------------------------------------------------
def main_online():
    client_id = sys.argv[1] if len(sys.argv) > 1 else input("client_id: ").strip()
    room_id = sys.argv[2] if len(sys.argv) > 2 else "room1"
    connection = NetworkClient(SERVER, room_id, client_id)
    while run_game(connection):
        from menu import run_menu

        connection = run_menu()
        if not connection:
            return


# ----------------------------------------------------------------------------
# Set up the window, player, level, cursor, and debug overlay for an open
# server connection, then run the main game loop until the player quits.
# ----------------------------------------------------------------------------
def run_game(net):
    debug = DebugOverlay(enabled=True, show_hitboxes=False, pos=(12, 68))

    # Initialize Pygame, create the window, virtual world canvas, and cursor
    pygame.init()
    fullscreen = False
    screen = make_screen(fullscreen)
    cursor = GameCursor()
    world = pygame.Surface((VIRTUAL_W, VIRTUAL_H))
    nickname_font = pygame.font.Font(None, NICKNAME_FONT_SIZE)
    hud_font = pygame.font.Font(None, 20)
    game_over_title_font = pygame.font.Font(None, 72)
    game_over_button_font = pygame.font.Font(None, 30)
    clock = pygame.time.Clock()

    # Load background (after make_screen so .convert() works), level, and player
    background = load_background()
    platforms = build_platforms()
    platform_visuals = build_level_visuals(platforms)
    clouds = build_clouds()
    solids = platforms + [cloud.rect for cloud in clouds]
    x, y = spawn_points(platforms)[net.place]
    player = Player(
        client_id=net.client_id,
        character_id=net.character_id,
        x=x,
        y=y,
        width=PLAYER_W,
        height=PLAYER_H,
    )
    weapon = None  # Start with empty hands; pick up a wand on the map with E
    weapon_hud = WeaponHUD()
    pickups = build_weapon_pickups(platforms)
    pygame.display.set_caption(
        f"platformer — {net.client_id} ({player.character.DISPLAY_NAME})"
    )

    # Other players currently in the room: client_id -> Player
    others = {}
    projectiles = []
    flashes = []
    game_event = Event()
    running = True
    return_to_menu = False

    # ========================================================================
    # Main game loop (runs once every frame until the player closes the game)
    # ========================================================================
    while running:
        # Limit frame rate to FPS and compute seconds passed since last frame
        dt = clock.tick(FPS) / 1000.0

        # Find the closest weapon pickup the player can interact with (key E)
        interact_rect = player.rect.inflate(30, 30)
        nearby_pickup = None
        for pickup in pickups:
            if interact_rect.colliderect(pickup.rect):
                nearby_pickup = pickup
                break

        # Handle window events, hotkeys, pickup/drop, jumping, and fire clicks
        fire_requested = False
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
                elif player.game_over and event.key in (
                    pygame.K_RETURN,
                    pygame.K_KP_ENTER,
                ):
                    return_to_menu = True
                    running = False
                elif event.key == pygame.K_SPACE:
                    player.jump(JUMP)
                elif event.key == pygame.K_h:
                    player.trigger_action("hit")
                elif event.key == pygame.K_e and nearby_pickup is not None:
                    old_weapon = weapon
                    weapon = create_weapon(nearby_pickup.weapon_id)
                    pickups.remove(nearby_pickup)
                    if old_weapon is not None:
                        pickups.append(
                            WeaponPickup(
                                old_weapon.weapon_id,
                                nearby_pickup.x,
                                nearby_pickup.y,
                            )
                        )
                    nearby_pickup = None
                elif event.key == pygame.K_q and weapon is not None:
                    pickups.append(
                        WeaponPickup(
                            weapon.weapon_id,
                            player.center_x,
                            player.rect.bottom - 22,
                        )
                    )
                    weapon = None
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if player.game_over:
                    if game_over_button_rect(screen).collidepoint(event.pos):
                        return_to_menu = True
                        running = False
                else:
                    fire_requested = True

        # From time to time an event changes the game for everyone in the room
        game_event.update(net.room_age, net.event_seed, player)

        # Read held movement keys (A/D), move player, and resolve collisions
        keys = pygame.key.get_pressed()
        dx = 0.0
        if keys[pygame.K_a]:
            dx -= SPEED
        if keys[pygame.K_d]:
            dx += SPEED

        player.update_physics(dx, GRAVITY, solids, VIRTUAL_W)
        if player.fell_out_of_world:
            player.lose_all_health()
        if weapon is not None:
            weapon.update(dt)

            # Hold LMB to keep the wand raised and auto-fire on cooldown
            mouse_held = (
                not player.knocked_out
                and not player.game_over
                and pygame.mouse.get_pressed()[0]
            )
            if not player.knocked_out and not player.game_over and (
                fire_requested or mouse_held
            ):
                if pygame.mouse.get_focused():
                    aim_x, aim_y = cursor.world_pos(screen, world)
                else:
                    aim_x = player.center_x + (100 if player.facing == "right" else -100)
                    aim_y = player.center_y
                if mouse_held:
                    weapon.hold_aim(player.center_x, player.center_y, aim_x, aim_y)
                new_shots, new_flashes = weapon.fire(
                    player.center_x,
                    player.center_y,
                    aim_x,
                    aim_y,
                    platforms=solids,
                )
                if new_shots or new_flashes:
                    projectiles.extend(new_shots)
                    flashes.extend(new_flashes)

            # Update player facing (shot direction overrides movement while firing)
            if weapon.facing_override is not None:
                player.facing = weapon.facing_override
            else:
                player.update_facing()
        else:
            player.update_facing()
            if fire_requested and player.trigger_action("attack"):
                for target in others.values():
                    if (
                        not target.knocked_out
                        and not target.invulnerable
                        and player.attack_rect.colliderect(target.rect)
                        and net.send_damage(
                            target.client_id,
                            ATTACK_DAMAGE,
                            debug=debug,
                        )
                    ):
                        target.take_damage(ATTACK_DAMAGE)
        player.update_animation(dt)

        # Move active projectiles, apply player hits via net.send_damage,
        # spawn flashes on platform/player hits, and fade active flashes
        alive_projectiles = []
        for proj in projectiles:
            if proj.update(dt, solids, VIRTUAL_W, VIRTUAL_H):
                hit_target = None
                if proj.damage > 0:
                    for target in others.values():
                        if target.knocked_out or target.invulnerable:
                            continue
                        if proj.rect.colliderect(target.rect) or target.rect.clipline(
                            proj.prev_pos, (proj.x, proj.y)
                        ):
                            hit_target = target
                            break
                if hit_target is not None:
                    if net.send_damage(
                        hit_target.client_id, proj.damage, debug=debug
                    ):
                        hit_target.take_damage(proj.damage)
                    flashes.append(
                        ImpactFlash(
                            proj.x,
                            proj.y,
                            color=proj.flash_color,
                            core_color=proj.flash_core,
                        )
                    )
                else:
                    alive_projectiles.append(proj)
            elif proj.hit_pos is not None:
                flashes.append(
                    ImpactFlash(
                        proj.hit_pos[0],
                        proj.hit_pos[1],
                        color=proj.flash_color,
                        core_color=proj.flash_core,
                    )
                )
        projectiles = alive_projectiles
        flashes = [flash for flash in flashes if flash.update(dt)]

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
                other.sync_remote_state(
                    msg.get("hp", MAX_HP),
                    msg.get("lives", other.lives),
                    msg.get("invulnerability", 0.0),
                )
                other.state = msg.get("state", "idle")
                other.character.set_state(other.state)
                other.facing = msg.get("facing", "right")
                other.upside_down = msg.get("upside_down", False)
            elif kind == "damage":
                target_id = msg.get("target_id")
                damage = msg.get("damage")
                if (
                    not isinstance(target_id, str)
                    or not isinstance(damage, int)
                    or isinstance(damage, bool)
                    or damage <= 0
                ):
                    continue
                if target_id == player.client_id:
                    player.take_damage(damage)
                    net.reset_snapshot()
                elif target_id in others:
                    others[target_id].take_damage(damage)
            elif kind == "player_joined":
                # Force resending our current state so the newcomer sees us
                net.reset_snapshot()
            elif kind == "player_left":
                others.pop(who, None)

        # A player without health loses a heart and, if any are left, appears again
        if player.knocked_out and player.lose_life():
            player.respawn(*choose_respawn_place(player, platforms, solids))

        # Draw the game world in order: background, platforms, clouds, other
        # players, local player, and optional hitboxes (toggled with F4)
        world.blit(background, (0, 0))

        for platform_visual in platform_visuals:
            platform_visual.draw(world)
        for cloud in clouds:
            cloud.draw(world)

        for pickup in pickups:
            pickup.draw(world)

        for other in others.values():
            other.update_remote(dt)
            if not other.knocked_out:
                other.draw(world)

        if not player.knocked_out:
            if weapon is not None and not weapon.is_firing:
                weapon.draw_holstered(world, player.center_x, player.center_y, player.facing)
            player.draw(world)
            if weapon is not None and weapon.is_firing:
                weapon.draw_active(world, player.center_x, player.center_y)

        for proj in projectiles:
            proj.draw(world)
        for flash in flashes:
            flash.draw(world)

        debug.draw_world_guides(
            world,
            solids,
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
                "speed": SPEED,
                "gravity": GRAVITY,
                "jump": JUMP,
            }

        weapon_debug_data = None
        if debug.show_weapon:
            if weapon is not None:
                weapon_debug_data = weapon.debug_info(active_shots=len(projectiles))
            else:
                weapon_debug_data = {"equipped": False, "active_shots": len(projectiles)}

        def draw_overlays(surf):
            visible_players = [
                other for other in others.values() if not other.knocked_out
            ]
            if not player.knocked_out:
                visible_players.append(player)
            draw_nicknames(surf, world, nickname_font, visible_players)
            draw_player_health_bars(surf, world, visible_players)
            draw_main_health_bar(surf, player, hud_font)
            draw_life_hearts(surf, player)
            if nearby_pickup is not None and not player.knocked_out and not player.game_over:
                pos = world_to_screen(surf, world, (nearby_pickup.x, nearby_pickup.rect.top - 6))
                draw_outlined_text(
                    surf, nickname_font, f"[E] {nearby_pickup.name}", midbottom=pos
                )
            weapon_hud.draw(surf, weapon, nearby_pickup=nearby_pickup)
            if debug_data is not None:
                debug.draw(surf, debug_data)
            if weapon_debug_data is not None:
                debug.draw_weapon_panel(surf, weapon_debug_data)
            if player.game_over:
                draw_game_over_overlay(
                    surf,
                    game_over_title_font,
                    game_over_button_font,
                )
            else:
                game_event.draw_banner(surf)
            cursor.draw(surf)

        present(screen, world, overlay=draw_overlays)

        # Send our current state to the server only when something changed
        net.send_state_if_changed(player, debug=debug)

    # Restore the OS cursor, shut down Pygame, and close the server connection
    cursor.restore()
    pygame.quit()
    net.close()
    return return_to_menu


# ----------------------------------------------------------------------------
# A random safe place. Those who are upside down need something above them.
# ----------------------------------------------------------------------------
def choose_respawn_place(player, platforms, solids):
    if player.upside_down:
        return random.choice(hanging_points(solids))
    return random.choice(spawn_points(platforms))


# ----------------------------------------------------------------------------
# Write nicknames above the characters. They are drawn on the screen, not in
# the world, because scaling the world would break the letters.
# ----------------------------------------------------------------------------
def draw_nicknames(screen, world, font, players):
    for player in players:
        center = point_above_head(screen, world, player, NICKNAME_DISTANCE)
        draw_outlined_text(screen, font, player.client_id, center=center)


# ----------------------------------------------------------------------------
# For those who are upside down "above the head" is lower on the screen.
# ----------------------------------------------------------------------------
def point_above_head(screen, world, player, distance):
    if player.upside_down:
        x, y = world_to_screen(screen, world, player.sprite_rect.midbottom)
        return x, y + distance
    x, y = world_to_screen(screen, world, player.sprite_rect.midtop)
    return x, y - distance


def draw_player_health_bars(screen, world, players):
    for player in players:
        center = point_above_head(screen, world, player, HEALTH_BAR_DISTANCE)
        heart_width = MAX_LIVES * 8 - 1
        cluster_width = 44 + 3 + heart_width
        left = round(center[0] - cluster_width / 2)
        left = max(0, min(left, screen.get_width() - cluster_width))
        rect = pygame.Rect(left, round(center[1] - 3), 44, 6)
        draw_health_bar(screen, rect, player.hp, MAX_HP)
        draw_player_life_hearts(screen, rect.right + 3, rect.y - 1, player.lives)


def draw_player_life_hearts(screen, x, y, lives):
    for index in range(MAX_LIVES):
        heart_x = x + index * 8
        color = (235, 55, 65) if index < lives else (75, 38, 42)
        pygame.draw.circle(screen, color, (heart_x + 2, y + 2), 2)
        pygame.draw.circle(screen, color, (heart_x + 5, y + 2), 2)
        pygame.draw.polygon(
            screen,
            color,
            [(heart_x, y + 2), (heart_x + 7, y + 2), (heart_x + 3, y + 7)],
        )


def draw_main_health_bar(screen, player, font):
    panel = pygame.Rect(12, 12, 230, 46)
    pygame.draw.rect(screen, (12, 16, 22), panel)
    pygame.draw.rect(screen, (245, 245, 245), panel, 1)

    label = font.render(f"HP: {player.hp}/{MAX_HP}", False, (245, 245, 245))
    screen.blit(label, (panel.x + 8, panel.y + 4))

    rect = pygame.Rect(panel.x + 8, panel.y + 26, panel.width - 16, 12)
    draw_health_bar(screen, rect, player.hp, MAX_HP)


def draw_life_hearts(screen, player):
    start_x = 252
    top = 23
    for index in range(MAX_LIVES):
        x = start_x + index * 29
        color = (235, 55, 65) if index < player.lives else (75, 38, 42)
        pygame.draw.circle(screen, color, (x + 7, top + 7), 7)
        pygame.draw.circle(screen, color, (x + 16, top + 7), 7)
        pygame.draw.polygon(
            screen,
            color,
            [(x, top + 8), (x + 23, top + 8), (x + 11, top + 22)],
        )


def draw_health_bar(screen, rect, hp, max_hp):
    ratio = max(0.0, min(hp / max_hp, 1.0))
    inner = rect.inflate(-2, -2)
    fill_width = round(inner.width * ratio)
    fill_color = (90, 210, 100) if ratio > 0.3 else (230, 65, 65)

    pygame.draw.rect(screen, (30, 30, 30), rect)
    if fill_width:
        fill = pygame.Rect(inner.x, inner.y, fill_width, inner.height)
        pygame.draw.rect(screen, fill_color, fill)
    pygame.draw.rect(screen, (245, 245, 245), rect, 1)


def game_over_button_rect(screen):
    width = min(360, screen.get_width() - 32)
    button = pygame.Rect(0, 0, width, 56)
    button.center = (screen.get_width() // 2, screen.get_height() // 2 + 54)
    return button


def draw_game_over_overlay(screen, title_font, button_font):
    shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 190))
    screen.blit(shade, (0, 0))

    title = title_font.render("GAME OVER", False, (255, 255, 255))
    title_rect = title.get_rect(
        center=(screen.get_width() // 2, screen.get_height() // 2 - 30)
    )
    screen.blit(title, title_rect)

    button = game_over_button_rect(screen)
    hovered = button.collidepoint(pygame.mouse.get_pos())
    button_color = (65, 145, 75) if hovered else (45, 105, 55)
    pygame.draw.rect(screen, button_color, button)
    pygame.draw.rect(screen, (245, 245, 245), button, 2)

    label = button_font.render("RETURN TO MAIN MENU", False, (255, 255, 255))
    screen.blit(label, label.get_rect(center=button.center))


if __name__ == "__main__":
    main_online()
