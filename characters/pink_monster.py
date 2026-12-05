from pathlib import Path

from characters.base import Character


class PinkMonster(Character):
    CHARACTER_ID = "pink"
    DISPLAY_NAME = "Pink Monster"
    ASSET_DIR = (
        Path(__file__).resolve().parent.parent
        / "assets"
        / "characters"
        / "pink_monster"
    )
