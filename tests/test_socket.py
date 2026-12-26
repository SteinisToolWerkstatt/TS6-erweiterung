import json
from queue import Queue
from threading import Thread
import unittest

from websockets.sync.server import serve
from remote import Remote
from channel import Channels


class RemoteIntegration(unittest.TestCase):
    def test_server_join_after_pairing_refreshes_snapshot_with_saved_grant(self):
        requests = Queue()
        received = Queue()

        def peer(ws):
            auth = json.loads(ws.recv(timeout=5))
            key = auth["payload"]["content"]["apiKey"]
            requests.put(key)
            connections = [] if not key else [{"id": 5, "clientId": 2, "status": 4,
                "clientInfos": [{"id": 2, "channelId": 3}, {"id": 7, "channelId": 3,
                    "properties": {"nickname": "Bereits da"}}]}]
            ws.send(json.dumps({"type": "auth", "payload": {"apiKey": "granted", "connections": connections}}))
            if not key:
                ws.send(json.dumps({"type": "connectStatusChanged", "payload": {"connectionId": 5, "status": 4}}))
            try:
                ws.recv(timeout=12)
            except Exception:
                return

        with serve(peer, "127.0.0.1", 0) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            app = Remote(server.socket.getsockname()[1], "", lambda k, v: received.put((k, v)))
            worker = Thread(target=app.run, daemon=True)
            worker.start()
            state = Channels()
            try:
                self.assertEqual(requests.get(timeout=8), "")
                self.assertEqual(requests.get(timeout=12), "granted")
                while not list(state.nearby()):
                    kind, event = received.get(timeout=8)
                    if kind == "event":
                        self.assertIsNone(state.apply(event))
            finally:
                app.close()
                server.shutdown()
                worker.join(timeout=8)

    def test_pair_snapshot_move_and_reuse_saved_key(self):
        for saved in ("", "existing"):
            received = Queue()
            requests = Queue()

            def peer(ws):
                requests.put(json.loads(ws.recv(timeout=5)))
                ws.send(json.dumps({"type": "auth", "status": {"code": 0}, "payload": {
                    "apiKey": "granted" if not saved else saved,
                    "connections": [{"id": 8, "status": 4, "clientId": 2, "clientInfos": [
                        {"id": 2, "channelId": 5, "properties": {"nickname": "Ich"}}]}]}}))
                ws.send(json.dumps({"type": "clientMoved", "payload": {"connectionId": 8, "clientId": 7,
                    "oldChannelId": "0", "newChannelId": "5", "visibility": 0,
                    "properties": {"nickname": "[XYNO] Panther | Kevin", "uniqueIdentifier": "uid"}}}))
                ws.wait_closed(timeout=5) if hasattr(ws, "wait_closed") else ws.close()

            with serve(peer, "127.0.0.1", 0) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                app = Remote(server.socket.getsockname()[1], saved, lambda k, v: received.put((k, v)))
                worker = Thread(target=app.run, daemon=True)
                worker.start()
                state = Channels()
                key = saved
                try:
                    auth = requests.get(timeout=8)
                    self.assertEqual(auth["type"], "auth")
                    self.assertEqual(auth["payload"]["content"]["apiKey"], saved)
                    while True:
                        kind, data = received.get(timeout=8)
                        if kind == "key":
                            key = data
                        if kind == "event" and state.apply(data):
                            break
                    self.assertEqual(key, saved or "granted")
                    self.assertEqual(next(state.nearby())[2].uid, "uid")
                finally:
                    app.close()
                    server.shutdown()
                    worker.join(timeout=8)
                self.assertFalse(worker.is_alive())
