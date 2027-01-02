# Harmless visual projectiles and short impact flashes (no damage logic yet).

import math

import pygame


class ImpactFlash:
    """Short expanding fiery flash shown when a shot hits a platform or wall."""

    def __init__(
        self,
        x: float,
        y: float,
        duration: float = 0.14,
        max_radius: int = 16,
        color: tuple[int, int, int] = (255, 130, 35),
        core_color: tuple[int, int, int] = (255, 245, 175),
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.duration = duration
        self.age = 0.0
        self.max_radius = max_radius
        self.color = color
        self.core_color = core_color

    def update(self, dt: float) -> bool:
        self.age += dt
        return self.age < self.duration

    def draw(self, surface: pygame.Surface) -> None:
        t = min(1.0, self.age / self.duration)
        alpha = int(230 * (1.0 - t))
        radius = max(2, int(4 + (self.max_radius - 4) * t))

        size = radius * 2 + 2
        glow = pygame.Surface((size, size), pygame.SRCALPHA)
        center = (size // 2, size // 2)
        pygame.draw.circle(glow, (*self.color, alpha), center, radius)
        core_r = max(1, int(radius * 0.5 * (1.0 - t * 0.6)))
        pygame.draw.circle(glow, (*self.core_color, alpha), center, core_r)
        surface.blit(glow, glow.get_rect(center=(round(self.x), round(self.y))))


class Projectile:
    """A straight-flying projectile sprite that disappears on walls or timeout."""

    # ------------------------------------------------------------------------
    # Initialize position, velocity from speed and angle (degrees, math coords:
    # 0 = right, +90 = up), collision radius, lifetime, and pre-rotated sprite.
    # ------------------------------------------------------------------------
    def __init__(
        self,
        x: float,
        y: float,
        angle_deg: float,
        speed: float,
        radius: int = 6,
        lifetime: float = 2.0,
        damage: int = 0,
        sprite: pygame.Surface | None = None,
        flash_color: tuple[int, int, int] = (255, 130, 35),
        flash_core: tuple[int, int, int] = (255, 245, 175),
    ) -> None:
        self.x = float(x)
        self.y = float(y)
        self.prev_pos: tuple[float, float] = (self.x, self.y)
        rad = math.radians(angle_deg)
        self.vx = math.cos(rad) * speed
        self.vy = -math.sin(rad) * speed  # Negative because pygame Y points down
        self.radius = radius
        self.lifetime = lifetime
        self.damage = damage
        self.age = 0.0
        self.hit_pos: tuple[float, float] | None = None
        self.flash_color = flash_color
        self.flash_core = flash_core

        # Pre-rotate the sprite once on spawn since the projectile flies straight
        self.sprite = (
            pygame.transform.rotate(sprite, angle_deg) if sprite is not None else None
        )

    @property
    def rect(self) -> pygame.Rect:
        r = self.radius
        return pygame.Rect(int(self.x - r), int(self.y - r), r * 2, r * 2)

    # ------------------------------------------------------------------------
    # Advance the projectile by dt seconds. Returns False when it should be
    # removed (expired, left the world bounds, or hit a platform).
    # Sets `self.hit_pos` when stopped by a platform so a flash can spawn there.
    # ------------------------------------------------------------------------
    def update(
        self,
        dt: float,
        platforms: list[pygame.Rect],
        world_w: int,
        world_h: int,
    ) -> bool:
        self.age += dt
        if self.age >= self.lifetime:
            return False

        prev_x, prev_y = self.x, self.y
        self.prev_pos = (prev_x, prev_y)
        self.x += self.vx * dt
        self.y += self.vy * dt

        if (
            self.x < -self.radius
            or self.x > world_w + self.radius
            or self.y < -self.radius
            or self.y > world_h + self.radius
        ):
            return False

        hit_rect = self.rect
        for platform in platforms:
            clipped = platform.clipline((prev_x, prev_y), (self.x, self.y))
            if clipped:
                self.hit_pos = (float(clipped[0][0]), float(clipped[0][1]))
                return False
            if hit_rect.colliderect(platform):
                self.hit_pos = (self.x, self.y)
                return False

        return True

    # ------------------------------------------------------------------------
    # Draw the projectile sprite centered on (self.x, self.y).
    # Falls back to a simple circle if no sprite was provided.
    # ------------------------------------------------------------------------
    def draw(self, surface: pygame.Surface) -> None:
        center = (round(self.x), round(self.y))
        if self.sprite is not None:
            surface.blit(self.sprite, self.sprite.get_rect(center=center))
        else:
            pygame.draw.circle(surface, (255, 115, 35), center, self.radius)
