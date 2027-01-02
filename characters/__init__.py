import random

from characters.dude_monster import DudeMonster
from characters.owlet_monster import OwletMonster
from characters.pink_monster import PinkMonster

CHARACTER_TYPES = {
    character.CHARACTER_ID: character
    for character in (PinkMonster, OwletMonster, DudeMonster)
}


def create_character(character_id):
    try:
        character_type = CHARACTER_TYPES[character_id]
    except KeyError:
        choices = ", ".join(sorted(CHARACTER_TYPES))
        raise ValueError(
            f"Unknown character '{character_id}'. Choose: {choices}"
        ) from None
    return character_type()


def random_free_character(taken):
    free = CHARACTER_TYPES.keys() - taken
    return random.choice(list(free))
