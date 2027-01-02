# Terraria-style weapons: holstered on the player when idle, drawn toward the
# click angle with recoil while firing, and ray-checked from player center so
# shots burst on platforms instead of passing through floors or walls.

import math
import time

import pygame

from config import WEAPONS_DIR
from projectiles import ImpactFlash, Projectile


# ============================================================================
# Weapon registry (add new wands here as sprites are added)
# ============================================================================

WEAPON_SPECS = {
    "fire_wand": {
        "name": "Fire Wand",
        "sprite": WEAPONS_DIR / "standard_wands" / "fire_wand.png",
        "base_angle": 45,  # Sprite tip points diagonally up-right (45 degrees)
        "scale": 3,  # Integer multiplier: 3x -> 48x48
        "pivot": (0.188, 0.812),  # Grip point on the bottom-left blue handle
        "tip_ratio": 0.90,  # Distance from handle to tip as fraction of sprite width
        "hand_offset": (10, 4),  # (dx, dy) from player center when firing
        "recoil": 6.0,  # Backward kick (px) right after firing
        "use_time": 0.35,  # Seconds the wand stays active in hand per shot
        "holstered_mode": "back",  # "back" (slung behind player) or "hidden"
        "damage": 15,
        "cooldown": 0.35,  # Seconds between shots
        "projectile_sprite": WEAPONS_DIR / "projectiles" / "fireball.png",
        "projectile_scale": 2,  # Integer multiplier: 2x -> 32x32
        "projectile_speed": 650.0,
        "projectile_radius": 7,
        "projectile_lifetime": 2.0,
        "flash_color": (255, 130, 35),
        "flash_core": (255, 245, 175),
        "pellets": 1,  # Shotgun wands can use > 1
        "spread_deg": 0.0,  # Shotgun wands can set spread angle
    },
    "green_wand": {
        "name": "Green Wand",
        "sprite": WEAPONS_DIR / "standard_wands" / "green_wand.png",
        "base_angle": 45,  # Sprite tip points diagonally up-right (45 degrees)
        "scale": 3,  # Integer multiplier: 3x -> 48x48
        "pivot": (0.188, 0.812),  # Grip point on the bottom-left handle
        "tip_ratio": 0.90,
        "hand_offset": (10, 4),
        "recoil": 3.5,  # Lighter kick for rapid fire
        "use_time": 0.12,
        "holstered_mode": "back",
        "damage": 7,  # Lower damage per shot, much higher fire rate
        "cooldown": 0.12,
        "projectile_sprite": WEAPONS_DIR / "projectiles" / "green_orb.png",
        "projectile_scale": 1,  # Native 16x16 glowing orb
        "projectile_speed": 760.0,
        "projectile_radius": 7,
        "projectile_lifetime": 1.8,
        "flash_color": (60, 235, 120),
        "flash_core": (215, 255, 225),
        "pellets": 1,
        "spread_deg": 0.0,
    },
}


# ============================================================================
# Weapon class & factory
# ============================================================================

class Weapon:
    """Terraria-style weapon with idle holster state, firing swing, and ray checks."""

    # ------------------------------------------------------------------------
    # Load weapon and projectile sprites and initialize firing state.
    # ------------------------------------------------------------------------
    def __init__(self, weapon_id, spec):
        self.weapon_id = weapon_id
        self.name = spec["name"]
        self.base_angle = spec["base_angle"]
        self.scale = int(spec.get("scale", 1))
        self.pivot = spec.get("pivot", (0.0, 1.0))
        self.tip_ratio = float(spec.get("tip_ratio", 0.85))
        self.hand_offset = spec.get("hand_offset", (10, 4))
        self.recoil_distance = float(spec.get("recoil", 6.0))
        self.use_time = float(spec.get("use_time", spec["cooldown"]))
        self.holstered_mode = spec.get("holstered_mode", "back")

        self.damage = spec["damage"]
        self.cooldown = spec["cooldown"]
        self.projectile_speed = spec["projectile_speed"]
        self.projectile_radius = spec.get("projectile_radius", 6)
        self.projectile_lifetime = spec.get("projectile_lifetime", 2.0)
        self.flash_color = spec.get("flash_color", (255, 130, 35))
        self.flash_core = spec.get("flash_core", (255, 245, 175))
        self.pellets = spec["pellets"]
        self.spread_deg = spec["spread_deg"]

        self.last_shot_time = 0.0
        self.use_remaining = 0.0
        self.shot_angle = 0.0
        self.last_hit_blocked = False

        image = pygame.image.load(str(spec["sprite"])).convert_alpha()
        if self.scale > 1:
            size = (image.get_width() * self.scale, image.get_height() * self.scale)
            image = pygame.transform.scale(image, size)
        self.sprite = image

        proj_path = spec.get("projectile_sprite")
        if proj_path is not None:
            proj_img = pygame.image.load(str(proj_path)).convert_alpha()
            proj_scale = int(spec.get("projectile_scale", 1))
            if proj_scale > 1:
                proj_size = (
                    proj_img.get_width() * proj_scale,
                    proj_img.get_height() * proj_scale,
                )
                proj_img = pygame.transform.scale(proj_img, proj_size)
            self.projectile_sprite = proj_img
        else:
            self.projectile_sprite = None

    @property
    def is_firing(self):
        return self.use_remaining > 0.0

    @property
    def facing_override(self):
        """Force the player to face the shot direction while actively firing."""
        if not self.is_firing:
            return None
        return "left" if abs(self.shot_angle) > 90 else "right"

    @property
    def current_recoil(self):
        if not self.is_firing or self.use_time <= 0.0:
            return 0.0
        return self.recoil_distance * (self.use_remaining / self.use_time)

    # ------------------------------------------------------------------------
    # Keep the wand raised in hand while the fire button is held down, and
    # track the cursor smoothly between shots.
    # ------------------------------------------------------------------------
    def hold_aim(self, center_x, center_y, target_x, target_y):
        if self.use_remaining <= 0.0:
            self.use_remaining = 0.01
        self.shot_angle = self.aim_angle(center_x, center_y, target_x, target_y)

    # ------------------------------------------------------------------------
    # Advance the active firing timer.
    # ------------------------------------------------------------------------
    def update(self, dt):
        if self.use_remaining > 0.0:
            self.use_remaining = max(0.0, self.use_remaining - dt)

    # ------------------------------------------------------------------------
    # Return the angle in degrees from (origin_x, origin_y) to (target_x, target_y).
    # Uses -dy because pygame's Y axis points down while rotation goes CCW.
    # ------------------------------------------------------------------------
    def aim_angle(self, origin_x, origin_y, target_x, target_y):
        return math.degrees(math.atan2(-(target_y - origin_y), target_x - origin_x))

    def cooldown_remaining(self):
        return max(0.0, self.cooldown - (time.monotonic() - self.last_shot_time))

    def can_fire(self):
        return self.cooldown_remaining() == 0.0

    def _hand_pos(self, center_x, center_y, facing):
        ox, oy = self.hand_offset
        return center_x + (ox if facing == "right" else -ox), center_y + oy

    def _tip_at(self, hand_x, hand_y, angle):
        rad = math.radians(angle)
        dist = self.sprite.get_width() * self.tip_ratio
        return hand_x + math.cos(rad) * dist, hand_y - math.sin(rad) * dist

    # ------------------------------------------------------------------------
    # Return the closest intersection point along (start -> end) against solid
    # platforms, or None if the path is completely clear.
    # ------------------------------------------------------------------------
    def _closest_platform_hit(self, start, end, platforms):
        best_point = None
        best_dist = None
        for rect in platforms:
            clipped = rect.clipline(start, end)
            if not clipped:
                continue
            hx, hy = clipped[0]
            dist = math.hypot(hx - start[0], hy - start[1])
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best_point = (float(hx), float(hy))
        return best_point

    # ------------------------------------------------------------------------
    # Fire from the player toward (target_x, target_y).
    # Locks the weapon angle for `use_time`, applies recoil, and ray-checks
    # player center -> wand tip:
    # - if clear: spawns projectiles at the tip
    # - if blocked by a floor/wall: spawns an ImpactFlash at the hit point
    # Returns (new_projectiles, new_flashes).
    # ------------------------------------------------------------------------
    def fire(self, center_x, center_y, target_x, target_y, platforms=()):
        if not self.can_fire():
            return [], []

        self.last_shot_time = time.monotonic()
        self.use_remaining = self.use_time
        self.shot_angle = self.aim_angle(center_x, center_y, target_x, target_y)

        facing = "left" if abs(self.shot_angle) > 90 else "right"
        hand_x, hand_y = self._hand_pos(center_x, center_y, facing)
        tip_x, tip_y = self._tip_at(hand_x, hand_y, self.shot_angle)

        hit = self._closest_platform_hit((center_x, center_y), (tip_x, tip_y), platforms)
        if hit is not None:
            self.last_hit_blocked = True
            return [], [
                ImpactFlash(
                    hit[0], hit[1], color=self.flash_color, core_color=self.flash_core
                )
            ]

        self.last_hit_blocked = False
        if self.pellets <= 1:
            angles = [self.shot_angle]
        else:
            step = self.spread_deg / (self.pellets - 1)
            start = self.shot_angle - self.spread_deg / 2
            angles = [start + i * step for i in range(self.pellets)]

        projectiles = [
            Projectile(
                x=tip_x,
                y=tip_y,
                angle_deg=angle,
                speed=self.projectile_speed,
                radius=self.projectile_radius,
                lifetime=self.projectile_lifetime,
                damage=self.damage,
                sprite=self.projectile_sprite,
                flash_color=self.flash_color,
                flash_core=self.flash_core,
            )
            for angle in angles
        ]
        return projectiles, []

    # ------------------------------------------------------------------------
    # Shared helper: rotate sprite around its handle pivot and blit at (px, py).
    # ------------------------------------------------------------------------
    def _blit_rotated(self, surface, pivot_world_x, pivot_world_y, angle):
        w, h = self.sprite.get_size()
        pivot_x = self.pivot[0] * w
        pivot_y = self.pivot[1] * h

        sprite = self.sprite
        if abs(angle) > 90:
            sprite = pygame.transform.flip(sprite, True, False)
            pivot_x = w - pivot_x
            rotate_angle = angle - (180 - self.base_angle)
        else:
            rotate_angle = angle - self.base_angle

        pivot_offset = pygame.math.Vector2(pivot_x - w / 2, pivot_y - h / 2)
        rotated_offset = pivot_offset.rotate(-rotate_angle)

        rotated = pygame.transform.rotate(sprite, rotate_angle)
        center = (pivot_world_x - rotated_offset.x, pivot_world_y - rotated_offset.y)
        surface.blit(rotated, rotated.get_rect(center=(round(center[0]), round(center[1]))))

    # ------------------------------------------------------------------------
    # Draw the weapon slung across the player's back when idle (behind sprite).
    # Does nothing if holstered_mode == "hidden".
    # ------------------------------------------------------------------------
    def draw_holstered(self, surface, center_x, center_y, player_facing):
        if self.holstered_mode != "back":
            return
        if player_facing == "right":
            angle = 132.0  # Points up-left over the back shoulder
            bx, by = center_x + 4, center_y + 5
        else:
            angle = 48.0  # Points up-right over the back shoulder
            bx, by = center_x - 4, center_y + 5
        self._blit_rotated(surface, bx, by, angle)

    # ------------------------------------------------------------------------
    # Draw the weapon in the player's front hand at the locked shot angle
    # with smooth backward recoil while `is_firing` is True.
    # ------------------------------------------------------------------------
    def draw_active(self, surface, center_x, center_y):
        if not self.is_firing:
            return
        facing = self.facing_override or "right"
        hand_x, hand_y = self._hand_pos(center_x, center_y, facing)
        rad = math.radians(self.shot_angle)
        recoil = self.current_recoil
        rx = hand_x - math.cos(rad) * recoil
        ry = hand_y + math.sin(rad) * recoil
        self._blit_rotated(surface, rx, ry, self.shot_angle)

    # ------------------------------------------------------------------------
    # Collect weapon state values for the [ Weapon Debug ] overlay panel (F5).
    # ------------------------------------------------------------------------
    def debug_info(self, active_shots=0):
        w, h = self.sprite.get_size()
        angle = self.shot_angle
        flipped = abs(angle) > 90
        rotate_angle = angle - (180 - self.base_angle) if flipped else angle - self.base_angle
        rem = self.cooldown_remaining()
        return {
            "id": self.weapon_id,
            "name": self.name,
            "sprite_size": f"{w}x{h}",
            "scale": self.scale,
            "base_angle": self.base_angle,
            "mode": "firing" if self.is_firing else f"idle ({self.holstered_mode})",
            "is_firing": self.is_firing,
            "use_rem": self.use_remaining,
            "use_time": self.use_time,
            "recoil": self.current_recoil,
            "angle": angle,
            "rotate_angle": rotate_angle,
            "flipped": flipped,
            "last_blocked": self.last_hit_blocked,
            "damage": self.damage,
            "cooldown": self.cooldown,
            "cooldown_rem": rem,
            "ready": rem == 0.0,
            "projectile_speed": self.projectile_speed,
            "pellets": self.pellets,
            "spread_deg": self.spread_deg,
            "active_shots": active_shots,
        }


# ============================================================================
# World weapon pickups
# ============================================================================

class WeaponPickup:
    """Floating weapon sprite lying on the map that players can pick up / swap."""

    def __init__(self, weapon_id, x, y, scale=2):
        spec = WEAPON_SPECS[weapon_id]
        self.weapon_id = weapon_id
        self.name = spec["name"]
        self.x = float(x)
        self.y = float(y)
        self.glow_color = spec.get("flash_color", (255, 220, 120))
        self._phase = (x * 0.05) % (math.pi * 2)

        image = pygame.image.load(str(spec["sprite"])).convert_alpha()
        self.sprite = pygame.transform.scale(
            image, (image.get_width() * scale, image.get_height() * scale)
        )
        r = max(self.sprite.get_size()) // 2 + 8
        self._glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(self._glow, (*self.glow_color, 65), (r, r), r)

    @property
    def rect(self):
        w, h = self.sprite.get_size()
        return pygame.Rect(int(self.x - w / 2), int(self.y - h / 2), w, h)

    def draw(self, surface):
        bob = math.sin(time.monotonic() * 3.5 + self._phase) * 4.0
        center = (round(self.x), round(self.y + bob))
        surface.blit(self._glow, self._glow.get_rect(center=center))
        surface.blit(self.sprite, self.sprite.get_rect(center=center))


# ----------------------------------------------------------------------------
# Build a Weapon instance by its ID in WEAPON_SPECS.
# ----------------------------------------------------------------------------
def create_weapon(weapon_id):
    if weapon_id not in WEAPON_SPECS:
        choices = ", ".join(sorted(WEAPON_SPECS))
        raise ValueError(f"Unknown weapon '{weapon_id}'. Choose: {choices}")
    return Weapon(weapon_id, WEAPON_SPECS[weapon_id])
