# Local player state, physics, collisions, animation, and network snapshot.

import math

import pygame

from characters import create_character
from config import (
    ATTACK_COOLDOWN,
    ATTACK_RANGE,
    INVULNERABILITY_AFTER_ACTION,
    MAX_FALL_SPEED,
    MAX_HP,
    MAX_LIVES,
    RESPAWN_INVULNERABILITY,
)


class Player:
    """Encapsulates everything belonging to the local player character."""

    def __init__(
        self,
        client_id: str,
        character_id: str,
        x: float,
        y: float,
        width: int = 24,
        height: int = 32,
    ) -> None:
        self.client_id = client_id
        self.character_id = character_id
        self.character = create_character(character_id)

        self.x = float(x)
        self.y = float(y)
        self.dx = 0.0
        self.vy = 0.0
        self.width = width
        self.height = height
        self.on_ground = True
        self.upside_down = False
        self.hp = MAX_HP
        self.lives = MAX_LIVES
        self.invulnerability_remaining = 0.0

        self.state = "idle"
        self.action_state: str | None = None
        self.action_remaining = 0.0
        self.attack_cooldown_remaining = 0.0

    @property
    def knocked_out(self) -> bool:
        return self.hp <= 0

    @property
    def game_over(self) -> bool:
        return self.lives <= 0

    @property
    def invulnerable(self) -> bool:
        return self.invulnerability_remaining > 0.0

    # Only possible upside down: at the bottom of the world there is the ground.
    @property
    def fell_out_of_world(self) -> bool:
        return self.upside_down and self.rect.bottom < 0

    @property
    def facing(self) -> str:
        return self.character.facing

    @facing.setter
    def facing(self, direction: str) -> None:
        self.character.facing = direction

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2

    @property
    def center_y(self) -> float:
        return self.y + self.height / 2

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(int(self.x), int(self.y), self.width, self.height)

    @property
    def attack_rect(self) -> pygame.Rect:
        overlap = min(4, ATTACK_RANGE)
        if self.facing == "left":
            left = self.rect.left - ATTACK_RANGE
        else:
            left = self.rect.right - overlap
        return pygame.Rect(
            left,
            self.rect.y,
            ATTACK_RANGE + overlap,
            self.height,
        )

    def jump(self, jump_velocity: float) -> None:
        if self.on_ground and not self.knocked_out and not self.game_over:
            self.vy = -jump_velocity if self.upside_down else jump_velocity
            self.on_ground = False
            self.shorten_invulnerability()

    # Every turn starts the fall anew, so nobody keeps flying the old way.
    def turn(self, upside_down: bool) -> None:
        if self.upside_down != upside_down:
            self.upside_down = upside_down
            self.vy = 0.0

    def trigger_action(self, action: str) -> bool:
        if self.knocked_out or self.game_over:
            return False
        if action == "attack" and self.attack_cooldown_remaining > 0.0:
            return False

        self.action_state = action
        self.action_remaining = self.character.animation_duration(action)
        if action == "attack":
            self.attack_cooldown_remaining = ATTACK_COOLDOWN
            self.shorten_invulnerability()
        return True

    def shorten_invulnerability(self) -> None:
        if self.invulnerable:
            self.invulnerability_remaining = min(
                self.invulnerability_remaining,
                INVULNERABILITY_AFTER_ACTION,
            )

    def take_damage(self, damage: int) -> int:
        if damage <= 0 or self.knocked_out or self.invulnerable:
            return 0

        damage_dealt = min(damage, self.hp)
        self.hp -= damage_dealt
        self.action_state = "hit"
        self.action_remaining = self.character.animation_duration("hit")
        return damage_dealt

    # Unlike a hit, it ignores the protection that players have after a respawn.
    def lose_all_health(self) -> None:
        self.invulnerability_remaining = 0.0
        self.take_damage(MAX_HP)

    def lose_life(self) -> bool:
        if not self.knocked_out or self.lives <= 0:
            return False
        self.lives -= 1
        return self.lives > 0

    def respawn(self, x: float, y: float) -> None:
        if self.game_over:
            return
        self.x = float(x)
        self.y = float(y)
        self.dx = 0.0
        self.vy = 0.0
        self.on_ground = False
        self.hp = MAX_HP
        self.invulnerability_remaining = RESPAWN_INVULNERABILITY
        self.action_state = None
        self.action_remaining = 0.0
        self.attack_cooldown_remaining = 0.0
        self.state = "idle"
        self.character.set_state(self.state)

    def sync_remote_state(self, hp, lives, invulnerability) -> None:
        if isinstance(hp, int) and not isinstance(hp, bool):
            self.hp = max(0, min(MAX_HP, hp))
        if isinstance(lives, int) and not isinstance(lives, bool):
            self.lives = max(0, min(MAX_LIVES, lives))
        if (
            isinstance(invulnerability, (int, float))
            and not isinstance(invulnerability, bool)
            and math.isfinite(invulnerability)
        ):
            self.invulnerability_remaining = max(
                0.0,
                min(RESPAWN_INVULNERABILITY, float(invulnerability)),
            )

    def update_remote(self, dt: float) -> None:
        self.invulnerability_remaining = max(
            0.0,
            self.invulnerability_remaining - dt,
        )
        self.character.update(dt)

    def update_facing(self) -> None:
        """Face left or right based on horizontal movement direction."""
        if self.knocked_out:
            return
        if self.dx < 0:
            self.facing = "left"
        elif self.dx > 0:
            self.facing = "right"

    def update_physics(
        self,
        dx: float,
        gravity: float,
        platforms: list[pygame.Rect],
        world_w: int,
    ) -> None:
        """Move player and resolve horizontal/vertical collisions separately."""
        # A player without hearts stays where they are
        if self.game_over:
            return
        self.dx = 0.0 if self.knocked_out else dx
        old_x = self.x
        self.x = max(0.0, min(self.x + self.dx, world_w - self.width))
        for platform in platforms:
            if self.rect.colliderect(platform):
                if self.dx > 0:
                    self.x = float(platform.left - self.width)
                elif self.dx < 0:
                    self.x = float(platform.right)
        if self.x != old_x:
            self.shorten_invulnerability()

        pull = -gravity if self.upside_down else gravity
        self.vy = pygame.math.clamp(self.vy + pull, -MAX_FALL_SPEED, MAX_FALL_SPEED)
        self.y += self.vy
        self.on_ground = False
        for platform in platforms:
            if not self.rect.colliderect(platform):
                continue
            if self.vy > 0:
                self.y = float(platform.top - self.height)
                self.on_ground = not self.upside_down
            elif self.vy < 0:
                self.y = float(platform.bottom)
                self.on_ground = self.upside_down
            self.vy = 0.0

    def update_animation(self, dt: float) -> None:
        self.invulnerability_remaining = max(
            0.0,
            self.invulnerability_remaining - dt,
        )
        self.attack_cooldown_remaining = max(
            0.0, self.attack_cooldown_remaining - dt
        )
        if self.knocked_out:
            self.state = "hit"
            self.character.set_state(self.state)
            self.character.update(dt)
            return

        movement_state = "air" if not self.on_ground else ("run" if self.dx else "idle")
        if self.action_remaining > 0.0:
            self.action_remaining = max(0.0, self.action_remaining - dt)
            if self.action_remaining == 0.0:
                self.action_state = None
        self.state = self.action_state or movement_state
        self.character.set_state(self.state)
        self.character.update(dt)

    # The sprite is bigger than the hitbox: same feet, same middle.
    @property
    def sprite_rect(self) -> pygame.Rect:
        frame = self.character.current_frame()
        if self.upside_down:
            return frame.get_rect(midtop=self.rect.midtop)
        return frame.get_rect(midbottom=self.rect.midbottom)

    def draw(self, surface: pygame.Surface) -> None:
        if self.invulnerable and int(self.invulnerability_remaining * 10) % 2 == 0:
            return
        frame = self.character.current_frame()
        surface.blit(
            pygame.transform.flip(frame, False, self.upside_down), self.sprite_rect
        )

    def snapshot(self) -> tuple[int, int, str, str, str, int, int, float, bool]:
        return (
            round(self.x),
            round(self.y),
            self.state,
            self.facing,
            self.character_id,
            self.hp,
            self.lives,
            round(self.invulnerability_remaining, 1),
            self.upside_down,
        )

    def move_payload(self) -> dict:
        snap = self.snapshot()
        return {
            "type": "move",
            "x": snap[0],
            "y": snap[1],
            "state": self.state,
            "facing": self.facing,
            "character": self.character_id,
            "hp": self.hp,
            "lives": self.lives,
            "invulnerability": round(self.invulnerability_remaining, 1),
            "upside_down": self.upside_down,
        }
