# 2d_platformer_client

Simple multiplayer 2D platformer client built with Pygame and WebSockets.
The server is in a separate repo: [2d_platformer_server](https://github.com/K1r1eWka/2d_platformer_server).

## Install

```bash
pip install -r requirements.txt
```

## Run

```bash
python menu.py
```

Type a nickname and a room name (up to 13 letters, digits, `_` or `-`), then press `Enter` or `Play`.

A room holds up to 3 players: the first one starts on the left, the second one on the right, the third one on the big platform in the center. Everyone in a room gets a different random character.

To skip the menu, pass the same things from the console:

```bash
python online_game.py <client_id> [room_id]
```

Copy `.env.example` to `.env` if you want to set a custom server address (defaults to `ws://127.0.0.1:8000`).

## Controls

Menu:

- `Tab` or mouse — switch field
- `Enter` — next empty field, or play
- `Esc` — quit

Game:

- `A` / `D` — move
- `Space` — jump
- `Mouse` — aim facing direction
- `LMB` — attack
- `H` — hit animation
- `F` — toggle fullscreen
- `F3` — toggle debug panel
- `F4` — toggle hitboxes
- `Esc` — quit

Each player starts with 100 HP and 3 lives. A successful melee hit deals
20 damage. Losing all HP consumes one life; if lives remain, the character
respawns at a random safe spawn point with full HP and 5 seconds of
invulnerability. Moving, jumping, or attacking shortens that protection to
0.5 seconds. At 0 lives the character disappears and a dark `GAME OVER` screen
is shown. Click `RETURN TO MAIN MENU` or press `Enter` to return to the menu.

After every 15 seconds of the usual game the whole room gets a random event that
lasts 15 seconds too. A banner with its name appears a second before it starts,
and `Back to normal!` appears a second before it ends. There is one event so far:

- `Gravity Flip!` — for 15 seconds everyone is upside down, falls up, and walks
  under the platforms and clouds. Flying out of the world costs one life.
