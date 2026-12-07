from pathlib import Path

import pygame

FRAME_SIZE = 32
DRAW_SIZE = 64
ANIMATION_FPS = 10
ACTION_STATES = {"attack", "hit"}
ANIMATION_FILES = {
    "idle": "idle.png",
    "run": "run.png",
    "jump": "jump.png",
    "attack": "attack.png",
    "hit": "hit.png",
}

_ANIMATION_CACHE = {}


class Character:
    CHARACTER_ID = ""
    DISPLAY_NAME = ""
    ASSET_DIR = Path()

    def __init__(self):
        if self.CHARACTER_ID not in _ANIMATION_CACHE:
            _ANIMATION_CACHE[self.CHARACTER_ID] = self._load_animations()
        self.animations = _ANIMATION_CACHE[self.CHARACTER_ID]
        self.state = "idle"
        self.frame_index = 0
        self.elapsed = 0.0
        self.facing = "right"

    def _load_animations(self):
        animations = {}
        for name, filename in ANIMATION_FILES.items():
            path = self.ASSET_DIR / filename
            sheet = pygame.image.load(str(path)).convert_alpha()
            if sheet.get_height() != FRAME_SIZE or sheet.get_width() % FRAME_SIZE:
                raise ValueError(f"Unexpected sprite sheet dimensions: {path}")

            frames = []
            for left in range(0, sheet.get_width(), FRAME_SIZE):
                frame = sheet.subsurface(
                    (left, 0, FRAME_SIZE, FRAME_SIZE)
                ).copy()
                frames.append(
                    pygame.transform.scale(frame, (DRAW_SIZE, DRAW_SIZE))
                )
            animations[name] = frames
        return animations

    def animation_duration(self, state):
        return len(self.animations[state]) / ANIMATION_FPS

    def set_state(self, state):
        if state == "air":
            state = "jump"
        if state not in self.animations:
            state = "idle"
        if state != self.state:
            self.state = state
            self.frame_index = 0
            self.elapsed = 0.0

    def update(self, dt):
        frames = self.animations[self.state]
        self.elapsed += dt
        frame_time = 1.0 / ANIMATION_FPS

        while self.elapsed >= frame_time:
            self.elapsed -= frame_time
            if self.state in ACTION_STATES:
                self.frame_index = min(self.frame_index + 1, len(frames) - 1)
            else:
                self.frame_index = (self.frame_index + 1) % len(frames)

    def current_frame(self):
        frame = self.animations[self.state][self.frame_index]
        if self.facing == "left":
            return pygame.transform.flip(frame, True, False)
        return frame
