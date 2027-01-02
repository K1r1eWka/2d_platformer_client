# WebSocket client wrapper: joining a room, background receiver, state sending.

import json
import threading
import time

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from characters import random_free_character
from config import FIELD, MAX_PLAYERS
from debug_overlay import format_remote_address

# No server at the address, or the server refused the connection
CONNECT_ERRORS = (OSError, WebSocketException)

# In seconds. The window does not respond while it waits for the server
CONNECT_TIMEOUT = 3

# In seconds. How long a newcomer waits for the players in the room to say hello
HELLO_TIMEOUT = 1


class RoomIsFull(Exception):
    pass


class NetworkClient:
    """Manages the WebSocket connection to the multiplayer server."""

    # ------------------------------------------------------------------------
    # Open the WebSocket connection, capture remote IP:port, choose a place and
    # a character, and start a background thread that listens for messages.
    # ------------------------------------------------------------------------
    def __init__(self, server_url, room_id, client_id):
        self.server_url = server_url
        self.room_id = room_id
        self.client_id = client_id

        self.ws = connect(
            f"{server_url}/ws/{room_id}?client_id={client_id}",
            open_timeout=CONNECT_TIMEOUT,
        )
        self.connected = True
        self.remote_addr = format_remote_address(self.ws)
        self.incoming = []
        self._last_sent_snapshot = None
        self.place, self.character_id = self._choose_place_and_character()
        self._say_hello()

        threading.Thread(target=self._receive_loop, daemon=True).start()

    # ------------------------------------------------------------------------
    # The new player gets the first free place and a random character that
    # nobody in the room has.
    # ------------------------------------------------------------------------
    def _choose_place_and_character(self):
        player_count = len(self._receive_message(CONNECT_TIMEOUT)["players"])
        if player_count >= MAX_PLAYERS:
            self.close()
            raise RoomIsFull(f"Room '{self.room_id}' already has {MAX_PLAYERS} players")

        taken_places, taken_characters = self._wait_for_hellos(player_count)
        place = first_free_place(taken_places, player_count)
        return place, random_free_character(taken_characters)

    # ------------------------------------------------------------------------
    # Everyone in the room greets a newcomer with a "hello" that names their
    # place and character. Wait for all of them, but not over HELLO_TIMEOUT.
    # Older clients name no place, and their character is only in "move".
    # ------------------------------------------------------------------------
    def _wait_for_hellos(self, player_count):
        places, characters = set(), set()
        deadline = time.monotonic() + HELLO_TIMEOUT
        try:
            while len(places) < player_count:
                message = self._receive_message(deadline - time.monotonic())
                if "place" in message:
                    places.add(message["place"])
                if "character" in message:
                    characters.add(message["character"])
        except TimeoutError:
            pass
        return places, characters

    # ------------------------------------------------------------------------
    # Receive one JSON message and store it, together with its byte size, in
    # `self.incoming` for the game loop.
    # ------------------------------------------------------------------------
    def _receive_message(self, timeout=None):
        raw = self.ws.recv(timeout)
        nbytes = len(raw.encode("utf-8")) if isinstance(raw, str) else len(raw)
        message = json.loads(raw)
        self.incoming.append((message, nbytes))
        return message

    # ------------------------------------------------------------------------
    # Background listener: receives messages until the connection is closed.
    # It also greets newcomers, because the game loop can not do it while the
    # window is still opening.
    # ------------------------------------------------------------------------
    def _receive_loop(self):
        try:
            while True:
                message = self._receive_message()
                if message.get("type") == "player_joined":
                    self._say_hello()
        except Exception:
            pass
        self.incoming.append(({"type": "disconnected"}, 0))

    # ------------------------------------------------------------------------
    # Send a JSON dictionary to the server and track outgoing bytes in debug.
    # Marks the client as disconnected if sending fails.
    # ------------------------------------------------------------------------
    def _send_json(self, data, debug=None):
        try:
            payload = json.dumps(data)
            self.ws.send(payload)
            if debug is not None:
                debug.record_tx(len(payload.encode("utf-8")))
            return True
        except Exception:
            self.connected = False
            return False

    # ------------------------------------------------------------------------
    # Tell the room which place and character this player has, so newcomers get
    # others. The FIELD preset is sent too, but nobody checks it yet.
    # ------------------------------------------------------------------------
    def _say_hello(self):
        self._send_json(
            {
                "type": "hello",
                "field": FIELD,
                "place": self.place,
                "character": self.character_id,
            }
        )

    # ------------------------------------------------------------------------
    # Return all messages queued since the last frame and clear the queue.
    # Also records incoming byte counts in the debug overlay when provided.
    # ------------------------------------------------------------------------
    def drain_messages(self, debug=None):
        messages = []
        while self.incoming:
            msg, nbytes = self.incoming.pop(0)
            if nbytes and debug is not None:
                debug.record_rx(nbytes)
            if msg.get("type") == "disconnected":
                self.connected = False
            messages.append(msg)
        return messages

    # ------------------------------------------------------------------------
    # Force the next frame to resend the player's current state (used when a
    # new player joins the room so they immediately see us).
    # ------------------------------------------------------------------------
    def reset_snapshot(self):
        self._last_sent_snapshot = None

    # ------------------------------------------------------------------------
    # Send the local player's position and animation state only when it has
    # changed since the last send, avoiding unnecessary packet spam.
    # ------------------------------------------------------------------------
    def send_state_if_changed(self, player, debug=None):
        current_snapshot = player.snapshot()
        if current_snapshot == self._last_sent_snapshot:
            return
        self._send_json(player.move_payload(), debug=debug)
        self._last_sent_snapshot = current_snapshot

    def send_damage(self, target_id, damage, debug=None):
        return self._send_json(
            {
                "type": "damage",
                "target_id": target_id,
                "damage": damage,
            },
            debug=debug,
        )

    # ------------------------------------------------------------------------
    # Close the WebSocket connection cleanly when leaving the game.
    # ------------------------------------------------------------------------
    def close(self):
        self.ws.close()


# ----------------------------------------------------------------------------
# A player who did not name a place is assumed to have the first free one, so
# one free place is skipped for each of them.
# ----------------------------------------------------------------------------
def first_free_place(taken, player_count):
    free = [place for place in range(MAX_PLAYERS) if place not in taken]
    silent_players = player_count - len(taken)
    return free[silent_players]
