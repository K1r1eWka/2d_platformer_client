# 2d_platformer_client

Simple multiplayer 2D platformer client built with Pygame and WebSockets.
The server is in a separate repo: [2d_platformer_server](https://github.com/K1r1eWka/2d_platformer_server).

## Install

```bash
pip install -r requirements.txt
```

## Run

```bash
python online_game.py <client_id> [room_id] [pink|owlet|dude]
```

Copy `.env.example` to `.env` if you want to set a custom server address (defaults to `ws://127.0.0.1:8000`).

## Controls

- `A` / `D` — move
- `Space` — jump
- `Mouse` — aim facing direction
- `LMB` — attack
- `H` — hit animation
- `F` — toggle fullscreen
- `F3` — toggle debug panel
- `F4` — toggle hitboxes
- `Esc` — quit
