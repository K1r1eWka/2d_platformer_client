# Text drawing shared by the menu and the game.

from config import CREAM, DARK_DIRT


# The anchor is any pygame.Rect position, for example center=(x, y).
def draw_text(canvas, font, text, color, **anchor):
    image = font.render(text, False, color)
    canvas.blit(image, image.get_rect(**anchor))


# The dark outline keeps the text readable on any background. Near the edge of
# the canvas the text is moved inside, so it is never cut off.
def draw_outlined_text(canvas, font, text, **anchor):
    letters = font.render(text, False, CREAM)
    outline = font.render(text, False, DARK_DIRT)
    place = letters.get_rect(**anchor).clamp(canvas.get_rect())
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            canvas.blit(outline, place.move(dx, dy))
    canvas.blit(letters, place)
