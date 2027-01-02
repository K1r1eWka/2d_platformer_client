# Screen-space HUD: single weapon slot in the bottom-left corner.

import pygame


class WeaponHUD:
    """Draws the player's single equipped-weapon slot (or Empty) on screen."""

    BG_COLOR = (12, 16, 22, 200)
    BORDER_ACTIVE = (120, 200, 255, 230)
    BORDER_EMPTY = (75, 95, 120, 190)
    TEXT_COLOR = (232, 238, 245)
    MUTED_COLOR = (150, 162, 178)
    READY_BAR = (100, 230, 130)
    COOL_BAR = (255, 170, 65)

    def __init__(self, slot_size: int = 84, margin: int = 12) -> None:
        self.slot_size = slot_size
        self.margin = margin
        self._font: pygame.font.Font | None = None
        self._small_font: pygame.font.Font | None = None

    def _ensure_fonts(self) -> None:
        if self._font is None:
            if not pygame.font.get_init():
                pygame.font.init()
            self._font = pygame.font.SysFont(
                "dejavusansmono,consolas,menlo,couriernew,monospace", 13
            )
            self._small_font = pygame.font.SysFont(
                "dejavusansmono,consolas,menlo,couriernew,monospace", 11
            )

    # ------------------------------------------------------------------------
    # Draw the bottom-left weapon slot showing either the equipped weapon
    # (sprite + name + cooldown bar) or "Empty".
    # ------------------------------------------------------------------------
    def draw(self, screen: pygame.Surface, weapon, nearby_pickup=None) -> None:
        self._ensure_fonts()
        assert self._font is not None and self._small_font is not None

        size = self.slot_size
        x = self.margin
        y = screen.get_height() - size - self.margin - 18

        box = pygame.Surface((size, size), pygame.SRCALPHA)
        box.fill(self.BG_COLOR)
        border = self.BORDER_ACTIVE if weapon is not None else self.BORDER_EMPTY
        pygame.draw.rect(box, border, box.get_rect(), 2)

        if weapon is not None:
            sprite = weapon.sprite
            max_icon = size - 22
            scale = min(1.0, max_icon / max(sprite.get_width(), sprite.get_height()))
            if scale < 1.0:
                icon_size = (
                    max(1, int(sprite.get_width() * scale)),
                    max(1, int(sprite.get_height() * scale)),
                )
                icon = pygame.transform.scale(sprite, icon_size)
            else:
                icon = sprite
            box.blit(icon, icon.get_rect(center=(size // 2, size // 2 - 4)))

            # Cooldown progress bar along the bottom inside edge of the slot
            rem = weapon.cooldown_remaining()
            progress = 1.0 if weapon.cooldown <= 0 else max(0.0, 1.0 - rem / weapon.cooldown)
            bar_x, bar_y = 6, size - 9
            bar_w, bar_h = size - 12, 4
            pygame.draw.rect(box, (40, 50, 62), (bar_x, bar_y, bar_w, bar_h))
            bar_color = self.READY_BAR if progress >= 1.0 else self.COOL_BAR
            pygame.draw.rect(box, bar_color, (bar_x, bar_y, int(bar_w * progress), bar_h))
        else:
            empty_surf = self._font.render("Empty", True, self.MUTED_COLOR)
            box.blit(empty_surf, empty_surf.get_rect(center=(size // 2, size // 2)))

        screen.blit(box, (x, y))

        # Label below the slot
        label_text = weapon.name if weapon is not None else "No weapon"
        if nearby_pickup is not None:
            label_text = f"E: {nearby_pickup.name}"
        elif weapon is not None:
            label_text = f"{weapon.name} (Q: drop)"
        label_color = self.READY_BAR if nearby_pickup is not None else self.MUTED_COLOR
        label = self._small_font.render(label_text, True, label_color)
        screen.blit(label, (x + 2, y + size + 3))
