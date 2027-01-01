# Floors and platforms

import pygame


def load_jungle_tiles(
    path: str, tile_size: int = 16
) -> dict[tuple[int, int], pygame.Surface]:
    """Load platform tiles (rows 0..3, cols 0..2) from the jungle tileset."""
    sheet = pygame.image.load(path).convert_alpha()
    src_tile = sheet.get_width() // 16

    tiles: dict[tuple[int, int], pygame.Surface] = {}
    for row in (0, 1, 2, 3):  # 0: grass top, 1: dirt, 2: bottom edge, 3: thin floating
        for col in (0, 1, 2):  # 0: left, 1: middle, 2: right
            area = pygame.Rect(col * src_tile, row * src_tile, src_tile, src_tile)
            cell = sheet.subsurface(area)
            tiles[(col, row)] = pygame.transform.scale(cell, (tile_size, tile_size))
    return tiles


def build_platform_surface(
    rect: pygame.Rect,
    tiles: dict[tuple[int, int], pygame.Surface],
    tile_size: int = 16,
    floating_bottom: bool = False,
) -> pygame.Surface:
    """Pre-render a tiled platform surface matching the given collision rect."""
    surface = pygame.Surface(rect.size, pygame.SRCALPHA)
    single_row = rect.height <= tile_size

    for y in range(0, rect.height, tile_size):
        if single_row:
            row = 3
        elif y == 0:
            row = 0
        elif floating_bottom and y + tile_size >= rect.height:
            row = 2
        else:
            row = 1

        for x in range(0, rect.width, tile_size):
            if x == 0:
                col = 0
            elif x + tile_size >= rect.width:
                col = 2
            else:
                col = 1
            surface.blit(tiles[(col, row)], (x, y))

    return surface


def make_platform_rect(
    virtual_w: int,
    virtual_h: int,
    fy: float,
    fw: float,
    tile_size: int = 16,
    fx: float | None = None,
    cx: float | None = None,
    tiles_high: int = 1,
) -> pygame.Rect:
    """Create a tile-snapped platform Rect from fractional world coordinates."""
    width = max(tile_size, round(fw * virtual_w / tile_size) * tile_size)
    if cx is not None:
        left = round((cx * virtual_w - width / 2) / tile_size) * tile_size
        # Keep centered platforms strictly symmetric on even-width tile grids
        if cx == 0.5 and (virtual_w - width) // 2 % tile_size != 0:
            if width > tile_size:
                width -= tile_size
            else:
                width += tile_size
            left = (virtual_w - width) // 2
    elif fx is not None:
        left = round(fx * virtual_w / tile_size) * tile_size
    else:
        raise ValueError("Provide either fx or cx for platform horizontal position")

    left = max(0, min(left, virtual_w - width))
    top = round(fy * virtual_h / tile_size) * tile_size
    height = max(tile_size, tiles_high * tile_size)
    return pygame.Rect(left, top, width, height)


class Platform:
    """Pre-rendered tiled platform or ground block."""

    def __init__(
        self,
        rect: pygame.Rect,
        tiles: dict[tuple[int, int], pygame.Surface],
        tile_size: int = 16,
        floating_bottom: bool = False,
    ) -> None:
        self.rect = rect
        self.tile_size = tile_size
        self.image = build_platform_surface(rect, tiles, tile_size, floating_bottom)

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self.image, self.rect.topleft)


class Ground(Platform):
    """Backward-compatible single-argument ground block loader."""

    def __init__(
        self, rect: pygame.Rect, tileset_path: str, tile_size: int = 16
    ) -> None:
        tiles = load_jungle_tiles(tileset_path, tile_size)
        super().__init__(rect, tiles, tile_size, floating_bottom=False)


def build_platforms_visuals(
    platforms: list[pygame.Rect],
    tileset_path: str,
    tile_size: int = 16,
) -> list[Platform]:
    """Load the tileset once and build visuals for ground + floating platforms."""
    tiles = load_jungle_tiles(tileset_path, tile_size)
    return [
        Platform(rect, tiles, tile_size, floating_bottom=(idx > 0))
        for idx, rect in enumerate(platforms)
    ]
