# Everyone turns upside down, falls up and walks under the platforms and clouds.


class GravityFlip:
    TITLE = "Gravity Flip!"

    def update(self, player):
        player.turn(upside_down=True)

    def finish(self, player):
        player.turn(upside_down=False)
