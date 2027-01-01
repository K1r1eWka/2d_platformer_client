# WebSocket client wrapper: background receiver thread and state sending.

import json
import threading

from websockets.sync.client import connect

from debug_overlay import format_remote_address


class NetworkClient:
    """Manages the WebSocket connection to the multiplayer server."""

    # ------------------------------------------------------------------------
    # Open the WebSocket connection, capture remote IP:port, and start a
    # background thread that listens for incoming messages from the server.
    # ------------------------------------------------------------------------
    def __init__(self, server_url, room_id, client_id):
        self.server_url = server_url
        self.room_id = room_id
        self.client_id = client_id

        self.ws = connect(f"{server_url}/ws/{room_id}?client_id={client_id}")
        self.connected = True
        self.remote_addr = format_remote_address(self.ws)
        self.incoming = []
        self._last_sent_snapshot = None

        threading.Thread(target=self._receive_loop, daemon=True).start()

    # ------------------------------------------------------------------------
    # Background listener: parses incoming JSON strings and stores each
    # message together with its byte size in `self.incoming`.
    # ------------------------------------------------------------------------
    def _receive_loop(self):
        try:
            for raw in self.ws:
                nbytes = len(raw.encode("utf-8")) if isinstance(raw, str) else len(raw)
                self.incoming.append((json.loads(raw), nbytes))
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
    # Tell the server which FIELD preset this client uses so mismatches
    # between players in the same room can be detected.
    # ------------------------------------------------------------------------
    def announce_field(self, field, debug=None):
        self._send_json({"type": "hello", "field": field}, debug=debug)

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

    # ------------------------------------------------------------------------
    # Close the WebSocket connection cleanly when leaving the game.
    # ------------------------------------------------------------------------
    def close(self):
        self.ws.close()
