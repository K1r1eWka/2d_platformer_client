# Clouds: solid like platforms, with a soft top and a flat bottom.

import pygame

from config import CLOUDS_DIR, VIRTUAL_H, VIRTUAL_W, WORLD_SCALE

# Parts of the picture that do not hold a player, in its own pixels
SOFT_TOP = 11
THIN_END = 7


class Cloud:
    # The place is given as fractions of the world size, like for platforms.
    def __init__(self, size, scale, center_x, bottom):
        scale *= WORLD_SCALE
        picture = pygame.image.load(CLOUDS_DIR / f"cloud_{size}.png").convert_alpha()
        self.image = pygame.transform.scale_by(picture, scale)
        self.image_rect = self.image.get_rect(
            midbottom=(center_x * VIRTUAL_W, bottom * VIRTUAL_H)
        )
        self.rect = pygame.Rect(
            self.image_rect.x + THIN_END * scale,
            self.image_rect.y + SOFT_TOP * scale,
            self.image_rect.width - 2 * THIN_END * scale,
            self.image_rect.height - SOFT_TOP * scale,
        )

    def draw(self, surface):
        surface.blit(self.image, self.image_rect)
