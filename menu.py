# Main menu: type a nickname and a room name, then join the game.
# Run: python menu.py

import os
import re

import pygame

from characters import CHARACTER_TYPES, create_character
from config import (
    CREAM,
    DARK_DIRT,
    DARK_GRASS,
    DIRT,
    FPS,
    GRASS,
    GROUND_H,
    LIGHT_DIRT,
    RED,
    SERVER,
    TILE,
)
from cursor import GameCursor
from level import build_level_visuals, load_background
from network import CONNECT_ERRORS, NetworkClient, RoomIsFull
from online_game import run_game
from screen_presenter import make_screen, present, screen_to_world
from text import draw_outlined_text, draw_text

TITLE = "Platformer"

# Other symbols break the server address, and longer names do not fit the box
NAME_PATTERN = re.compile(r"[\w-]{1,13}")

# The canvas is small on purpose: scaled up to the window, it shows big pixels
MENU_W, MENU_H = 480, 270
CENTER_X = MENU_W // 2
GROUND = pygame.Rect(0, MENU_H - GROUND_H, MENU_W, GROUND_H)
PANEL = pygame.Rect(CENTER_X - 9 * TILE, 36, 18 * TILE, 9 * TILE)
NICKNAME_BOX = pygame.Rect(CENTER_X - 128, 64, 256, 18)
ROOM_BOX = NICKNAME_BOX.move(0, 38)
PLAY_BUTTON = pygame.Rect(CENTER_X - 40, 128, 80, 18)
TITLE_CENTER = (CENTER_X, 19)
ERROR_CENTER = (CENTER_X, 157)
TEXT_SIZE = 22
TITLE_SIZE = 38


def main():
    while True:
        connection = run_menu()
        if not connection or not run_game(connection):
            return


# Returns the connection to the chosen room, or None if the menu was closed.
def run_menu():
    accept_first_click()
    pygame.init()
    screen = make_screen(fullscreen=False)
    pygame.display.set_caption(TITLE)
    canvas = pygame.Surface((MENU_W, MENU_H))
    cursor = GameCursor()
    clock = pygame.time.Clock()
    scene = MenuScene()
    form = JoinForm()

    while form.is_open:
        dt = clock.tick(FPS) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                form.handle_click(screen_to_world(screen, canvas, event.pos))
            else:
                form.handle_event(event)
        scene.update(dt)
        scene.draw(canvas)
        form.draw(canvas)
        present(screen, canvas, overlay=cursor.draw)

    return form.connection


# By default a click on an inactive window only activates it and is then lost.
def accept_first_click():
    os.environ["SDL_MOUSE_FOCUS_CLICKTHROUGH"] = "1"


# The window is frozen while it connects. Clicks and keys pressed meanwhile are
# dropped, otherwise each of them could connect again.
def drop_impatient_clicks():
    pygame.event.clear((pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN))


# Everything around the form: background, ground, title, animated characters.
class MenuScene:
    def __init__(self):
        self.background = pygame.transform.scale(load_background(), (MENU_W, MENU_H))
        self.platform_visuals = build_level_visuals([GROUND, PANEL])
        self.characters = [
            create_character(character_id) for character_id in CHARACTER_TYPES
        ]
        self.title_font = pygame.font.Font(None, TITLE_SIZE)

    def update(self, dt):
        for character in self.characters:
            character.update(dt)

    def draw(self, canvas):
        canvas.blit(self.background, (0, 0))
        for platform_visual in self.platform_visuals:
            platform_visual.draw(canvas)
        self._draw_characters(canvas)
        draw_outlined_text(canvas, self.title_font, TITLE, center=TITLE_CENTER)

    def _draw_characters(self, canvas):
        gap = MENU_W // (len(self.characters) + 1)
        for place, character in enumerate(self.characters, start=1):
            frame = character.current_frame()
            canvas.blit(frame, frame.get_rect(midbottom=(place * gap, GROUND.top)))


class JoinForm:
    def __init__(self):
        self.font = pygame.font.Font(None, TEXT_SIZE)
        self.nickname = TextField("Nickname", NICKNAME_BOX, self.font)
        self.room = TextField("Room name", ROOM_BOX, self.font)
        self.fields = [self.nickname, self.room]
        self.active_field = self.nickname
        self.error = ""
        self.connection = None
        self.is_open = True

    def handle_click(self, position):
        if PLAY_BUTTON.collidepoint(position):
            self._press_play()
        for field in self.fields:
            if field.click_area.collidepoint(position):
                self.active_field = field

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.is_open = False
        elif event.type == pygame.TEXTINPUT:
            self.error = ""
            self.active_field.type_text(event.text)
        elif event.type == pygame.KEYDOWN:
            self._handle_key(event.key)

    def _handle_key(self, key):
        if key == pygame.K_ESCAPE:
            self.is_open = False
        elif key == pygame.K_BACKSPACE:
            self.active_field.erase_last_letter()
        elif key == pygame.K_TAB:
            self._activate_next_field()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._press_enter()

    def _activate_next_field(self):
        next_index = self.fields.index(self.active_field) + 1
        self.active_field = self.fields[next_index % len(self.fields)]

    # From a filled field Enter leads to the empty one, otherwise it means Play.
    def _press_enter(self):
        empty_fields = self._find_empty_fields()
        if empty_fields and self.active_field.text:
            self.active_field = empty_fields[0]
        else:
            self._press_play()

    def _press_play(self):
        empty_fields = self._find_empty_fields()
        if empty_fields:
            self._ask_to_fill(empty_fields)
        else:
            self._join_room()
            drop_impatient_clicks()

    def _find_empty_fields(self):
        return [field for field in self.fields if not field.text]

    def _ask_to_fill(self, empty_fields):
        names = [f"a {field.label.lower()}" for field in empty_fields]
        self.error = "Enter " + " and ".join(names)
        self.active_field = empty_fields[0]

    def _join_room(self):
        try:
            self.connection = NetworkClient(SERVER, self.room.text, self.nickname.text)
            self.is_open = False
        except CONNECT_ERRORS:
            self.error = "Can't reach the server. Try again."
        except RoomIsFull:
            self.error = "This room is full. Try another one."

    def draw(self, canvas):
        for field in self.fields:
            field.draw(canvas)
        self.active_field.draw_focus(canvas)
        draw_box(canvas, PLAY_BUTTON, fill=GRASS, border=DARK_GRASS)
        draw_text(canvas, self.font, "Play", DARK_DIRT, center=PLAY_BUTTON.center)
        draw_text(canvas, self.font, self.error, RED, center=ERROR_CENTER)


# The label above the box belongs to the field, so a click on it counts too.
class TextField:
    def __init__(self, label, box, font):
        self.label = label
        self.box = box
        self.click_area = box.union(box.move(0, -font.get_height()))
        self.text_area = box.inflate(-12, -8)
        self.font = font
        self.text = ""

    def type_text(self, typed_text):
        new_text = self.text + typed_text
        if NAME_PATTERN.fullmatch(new_text):
            self.text = new_text

    def erase_last_letter(self):
        self.text = self.text[:-1]

    def draw(self, canvas):
        draw_box(canvas, self.box, fill=DIRT, border=LIGHT_DIRT)
        draw_text(canvas, self.font, self.label, CREAM, bottomleft=self.box.topleft)
        draw_text(canvas, self.font, self.text, CREAM, midleft=self.text_area.midleft)

    # The green border and caret show where the next letter goes.
    def draw_focus(self, canvas):
        text_width, _ = self.font.size(self.text)
        caret = self.text_area.move(text_width, 0)
        caret.width = 1
        pygame.draw.rect(canvas, GRASS, caret)
        pygame.draw.rect(canvas, GRASS, self.box, 1)


def draw_box(canvas, box, fill, border):
    pygame.draw.rect(canvas, fill, box)
    pygame.draw.rect(canvas, border, box, 1)


if __name__ == "__main__":
    main()
