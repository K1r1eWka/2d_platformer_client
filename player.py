# Local player state, physics, collisions, animation, and network snapshot.

import pygame

from characters import create_character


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

        self.state = "idle"
        self.action_state: str | None = None
        self.action_remaining = 0.0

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

    def jump(self, jump_velocity: float) -> None:
        if self.on_ground:
            self.vy = jump_velocity
            self.on_ground = False

    def trigger_action(self, action: str) -> None:
        self.action_state = action
        self.action_remaining = self.character.animation_duration(action)

    def update_facing(self, cursor_x: float | None = None) -> None:
        """Look toward the cursor X if provided, otherwise follow movement."""
        if cursor_x is not None:
            self.facing = "left" if cursor_x < self.center_x else "right"
        elif self.dx < 0:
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
        self.dx = dx
        self.x = max(0.0, min(self.x + self.dx, world_w - self.width))
        for platform in platforms:
            if self.rect.colliderect(platform):
                if self.dx > 0:
                    self.x = float(platform.left - self.width)
                elif self.dx < 0:
                    self.x = float(platform.right)

        self.vy += gravity
        self.y += self.vy
        self.on_ground = False
        for platform in platforms:
            if not self.rect.colliderect(platform):
                continue
            if self.vy > 0:
                self.y = float(platform.top - self.height)
                self.on_ground = True
            elif self.vy < 0:
                self.y = float(platform.bottom)
            self.vy = 0.0

    def update_animation(self, dt: float) -> None:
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
        return frame.get_rect(midbottom=self.rect.midbottom)

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.character.current_frame(), self.sprite_rect)

    def snapshot(self) -> tuple[int, int, str, str, str]:
        return (
            round(self.x),
            round(self.y),
            self.state,
            self.facing,
            self.character_id,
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
        }
