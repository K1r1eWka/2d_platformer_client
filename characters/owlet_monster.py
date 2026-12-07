from pathlib import Path

from characters.base import Character


class OwletMonster(Character):
    CHARACTER_ID = "owlet"
    DISPLAY_NAME = "Owlet Monster"
    ASSET_DIR = (
        Path(__file__).resolve().parent.parent
        / "assets"
        / "characters"
        / "owlet_monster"
    )
