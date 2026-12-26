import json
from queue import Queue
from threading import Thread
import unittest

from websockets.sync.server import serve
from remote import Remote
from channel import Channels


class RemoteIntegration(unittest.TestCase):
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
