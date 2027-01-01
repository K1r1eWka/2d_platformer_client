# Custom in-game crosshair cursor with screen -> world coordinate mapping.

import pygame

from screen_presenter import screen_to_world


class GameCursor:
    """Draws a crisp '+' crosshair on the real screen and maps it to world coords."""

    def __init__(
        self,
        size: int = 8,
        thickness: int = 2,
        color: tuple[int, int, int] = (255, 255, 255),
        outline_color: tuple[int, int, int] = (15, 20, 28),
    ) -> None:
        self.size = size
        self.thickness = thickness
        self.color = color
        self.outline_color = outline_color
        pygame.mouse.set_visible(False)

    def world_pos(
        self, screen: pygame.Surface, world: pygame.Surface
    ) -> tuple[float, float]:
        """Return current mouse coordinates converted into virtual world space."""
        return screen_to_world(screen, world, pygame.mouse.get_pos())

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the '+' cursor at the current mouse position inside the window."""
        if not pygame.mouse.get_focused():
            return
        mx, my = pygame.mouse.get_pos()
        s = self.size
        outline_w = self.thickness + 2

        # Dark outline so the crosshair stays visible on both bright sky and dark dirt
        pygame.draw.line(screen, self.outline_color, (mx - s, my), (mx + s, my), outline_w)
        pygame.draw.line(screen, self.outline_color, (mx, my - s), (mx, my + s), outline_w)

        # Inner '+' lines
        pygame.draw.line(screen, self.color, (mx - s, my), (mx + s, my), self.thickness)
        pygame.draw.line(screen, self.color, (mx, my - s), (mx, my + s), self.thickness)

    def restore(self) -> None:
        """Restore the operating system cursor."""
        pygame.mouse.set_visible(True)
