from pathlib import Path

from characters.base import Character


class DudeMonster(Character):
    CHARACTER_ID = "dude"
    DISPLAY_NAME = "Dude Monster"
    ASSET_DIR = (
        Path(__file__).resolve().parent.parent
        / "assets"
        / "characters"
        / "dude_monster"
    )
