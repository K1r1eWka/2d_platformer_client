# Game events. A room lives in rounds: the usual game, a banner with the name of
# the next event, and the event itself. Another banner says that it is ending.

import random

import pygame

from config import CREAM, DIRT, LIGHT_DIRT
from events.gravity_flip import GravityFlip
from text import draw_text

# Add a new event here, and it will start to happen in the game
EVENT_TYPES = [GravityFlip]

# In seconds
USUAL_GAME_TIME = 15
BANNER_TIME = 1
EVENT_TIME = 15
EVENT_START = USUAL_GAME_TIME + BANNER_TIME
ROUND_TIME = EVENT_START + EVENT_TIME

END_TITLE = "Back to normal!"
BANNER_FONT_SIZE = 72


class Event:
    def __init__(self):
        self.font = pygame.font.Font(None, BANNER_FONT_SIZE)
        self.round_id = None
        self.current_event = None
        self.banner_title = None

    # Everyone in a room has the same room age and seed, so the same event
    # comes to all of them at the same time.
    def update(self, room_age, seed, player):
        round_number, moment = divmod(room_age, ROUND_TIME)
        self._switch_round(f"{seed}-{round_number}", player)
        self.banner_title = self._choose_banner_title(moment)
        if moment >= EVENT_START:
            self.current_event.update(player)

    def _switch_round(self, round_id, player):
        if round_id == self.round_id:
            return
        if self.current_event:
            self.current_event.finish(player)
        self.round_id = round_id
        self.current_event = self.random_event()

    # Random, but the same for everyone in the room: they have the same round id.
    def random_event(self):
        event_type = random.Random(self.round_id).choice(EVENT_TYPES)
        return event_type()

    # There is a banner right before the event starts and right before it ends.
    def _choose_banner_title(self, moment):
        if USUAL_GAME_TIME <= moment < EVENT_START:
            return self.current_event.TITLE
        if moment >= ROUND_TIME - BANNER_TIME:
            return END_TITLE
        return None

    def draw_banner(self, screen):
        if self.banner_title is None:
            return
        banner = pygame.Rect((0, 0), self.font.size(self.banner_title)).inflate(80, 40)
        banner.center = screen.get_rect().center
        pygame.draw.rect(screen, DIRT, banner)
        pygame.draw.rect(screen, LIGHT_DIRT, banner, 4)
        draw_text(screen, self.font, self.banner_title, CREAM, center=banner.center)
