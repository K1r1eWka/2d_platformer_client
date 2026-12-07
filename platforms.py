# Floors and platforms

import pygame


class Ground:
    # Pre-rendered tiled floor

    def __init__(self, rect: pygame.Rect, tileset_path: str, tile_size: int = 16) -> None:
        self.rect = rect
        self.tile_size = tile_size
        tiles = self._load_tiles(tileset_path)
        self.image = self._build_surface(tiles)

    def _load_tiles(self, path: str) -> dict[tuple[int, int], pygame.Surface]:
        sheet = pygame.image.load(path).convert_alpha()
        src_tile = sheet.get_width() // 16

        tiles = {}
        for row in (0, 1):  # 0: grass, 1: dirt
            for col in (0, 1, 2):  # 0: left, 1: middle, 2: right
                area = pygame.Rect(col * src_tile, row * src_tile, src_tile, src_tile)
                cell = sheet.subsurface(area)
                tiles[(col, row)] = pygame.transform.scale(
                    cell, (self.tile_size, self.tile_size)
                )
        return tiles

    def _build_surface(self, tiles: dict[tuple[int, int], pygame.Surface]) -> pygame.Surface:
        surface = pygame.Surface(self.rect.size, pygame.SRCALPHA)

        for y in range(0, self.rect.height, self.tile_size):
            row = 0 if y == 0 else 1
            for x in range(0, self.rect.width, self.tile_size):
                if x == 0:
                    col = 0
                elif x + self.tile_size >= self.rect.width:
                    col = 2
                else:
                    col = 1
                surface.blit(tiles[(col, row)], (x, y))

        return surface

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.image, self.rect.topleft)
