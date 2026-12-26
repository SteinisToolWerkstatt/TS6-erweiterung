import json
import threading
import time

import websocket

EVENTS = {"auth", "clientMoved", "clientPropertiesUpdated", "connectStatusChanged"}


class Remote:
    def __init__(self, port, api_key, emit):
        self.port = port
        self.key = api_key
        self.emit = emit
        self.stop = threading.Event()
        self.sock = None

    def close(self):
        self.stop.set()
        if self.sock:
            self.sock.abort()

    def run(self):
        while not self.stop.is_set():
            sock = None
            try:
                self.emit("status", "Warte auf TS6 · Remote Apps in den Einstellungen aktivieren")
                sock = websocket.create_connection(
                    "ws://127.0.0.1:%d" % self.port, timeout=3, suppress_origin=True,
                    http_no_proxy=["127.0.0.1", "localhost"])
                self.sock = sock
                sock.settimeout(1)
                sock.send(json.dumps({"type": "auth", "payload": {
                    "identifier": "de.steinistoolwerkstatt.kanalansage", "version": "0.1.0",
                    "name": "TS6-Kanalansage", "description": "Lokale Rufnamen beim Kanalbeitritt",
                    "content": {"apiKey": self.key},
                }}))
                self.emit("status", "Bitte die Kanalansage unter TS6 → Remote Apps erlauben.")
                authorized = False
                refresh_at = None
                while not self.stop.is_set():
                    if refresh_at is not None and time.monotonic() >= refresh_at:
                        break
                    try:
                        raw = sock.recv()
                    except websocket.WebSocketTimeoutException:
                        continue
                    if not raw:
                        break
                    event = json.loads(raw)
                    kind = event.get("type")
                    if kind == "auth":
                        if str((event.get("status") or {}).get("code", 0)) != "0":
                            self.emit("status", "TS6 hat die Freigabe abgelehnt. Zum erneuten Koppeln auf „Neu verbinden“ klicken.")
                            return
                        authorized = True
                        new_key = (event.get("payload") or {}).get("apiKey")
                        if new_key and new_key != self.key:
                            self.key = new_key
                            self.emit("key", new_key)
                        # Some TS6 builds omit connection details when the app pairs
                        # before joining a server. Fetch a fresh silent snapshot.
                        connections = (event.get("payload") or {}).get("connections")
                        refresh_at = time.monotonic() + 15 if self.key and not connections else None
                        self.emit("status", "Mit TS6 verbunden")
                    elif authorized and kind == "connectStatusChanged" and self.key:
                        if str((event.get("payload") or {}).get("status")) == "4":
                            refresh_at = time.monotonic() + 1
                    if authorized and kind in EVENTS:
                        self.emit("event", event)
            except (OSError, ValueError, websocket.WebSocketException):
                pass
            finally:
                self.sock = None
                if sock:
                    sock.close(timeout=1)
                self.emit("reset", None)
            self.stop.wait(3)
