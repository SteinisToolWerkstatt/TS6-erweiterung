import tempfile
import unittest
from pathlib import Path

from channel import Channels, Movement, Person, automatic
from settings import Settings


def evt(kind, **data):
    return {"type": kind, "payload": data}


class Protocol(unittest.TestCase):
    def setUp(self):
        self.app = Channels()
        self.snapshot = evt("auth", connections=[{"id": 1, "clientId": 2, "status": 4,
            "clientInfos": [{"id": 3, "channelId": 4, "properties": {"nickname": "Alt"}},
                            {"id": 2, "channelId": 5, "properties": {"nickname": "Ich"}}]}])
        self.assertIsNone(self.app.apply(self.snapshot))

    def move(self, cid, src, dest, **extra):
        return self.app.apply(evt("clientMoved", connectionId=1, clientId=cid,
                                  oldChannelId=str(src), newChannelId=str(dest), **extra))

    def test_move_force_duplicates_leave_rejoin(self):
        self.assertEqual(self.move(3, 4, 5), Movement("1", "3", Person("5", "Alt"), False))
        self.assertIsNone(self.move(3, 4, 5))
        self.assertEqual(self.move(3, 5, 0), Movement("1", "3", Person("5", "Alt"), True))
        self.assertIsNone(self.move(3, 5, 0))
        self.assertEqual(self.move(3, 0, 5, properties={"nickname": "Neu"}), Movement("1", "3", Person("5", "Neu"), False))
        self.assertIsNone(self.move(2, 5, 4))
        self.assertEqual(list(self.app.nearby()), [])

    def test_delayed_name_and_hidden_or_other_server(self):
        self.assertIsNone(self.move(6, 0, 5))
        event = evt("clientPropertiesUpdated", connectionId=1, clientId=6, properties={"nickname": "Joe"})
        self.assertEqual(self.app.apply(event), Movement("1", "6", Person("5", "Joe"), False))
        self.assertIsNone(self.app.apply(event))
        self.assertEqual(self.move(6, 5, 4, visibility=2), Movement("1", "6", Person("5", "Joe"), True))
        self.assertIsNone(self.app.apply(evt("clientMoved", connectionId=8, clientId=6, newChannelId=5,
                                              properties={"nickname": "Joe"})))
        self.app.apply(evt("connectStatusChanged", connectionId=1, status=0))
        self.assertEqual(list(self.app.nearby()), [])

    def test_connections_after_app_start_and_reconnect(self):
        self.app.apply(evt("auth", connections=[]))
        self.app.apply(evt("connectStatusChanged", connectionId=1, status=3, info={"clientId": 2}))
        self.assertIsNone(self.move(2, 0, 5))
        self.assertIsNone(self.move(3, 0, 5, properties={"nickname": "Bereits da"}))
        self.app.apply(evt("connectStatusChanged", connectionId=1, status=4, info={"clientId": 2}))
        self.assertEqual(self.move(4, 0, 5, properties={"nickname": "Max"}), Movement("1", "4", Person("5", "Max"), False))
        self.assertIsNone(self.app.apply(self.snapshot))
        self.assertEqual(list(self.app.nearby()), [])

    def test_optional_connection_field_is_only_inferred_for_a_single_server(self):
        conn = self.snapshot["payload"]["connections"][0]
        conn["connectionId"] = conn.pop("id")
        self.app.apply(self.snapshot)
        move = evt("clientMoved", clientId=3, oldChannelId=4, newChannelId=5)
        self.assertEqual(self.app.apply(move), Movement("1", "3", Person("5", "Alt"), False))
        self.snapshot["payload"]["connections"].append(dict(conn, connectionId=7))
        self.app.apply(self.snapshot)
        self.assertIsNone(self.app.apply(move))

    def test_move_out_keeps_last_known_name_and_uid(self):
        self.assertIsNone(self.move(3, 4, 6))
        self.move(3, 6, 5, properties={"nickname": "Pilot | Joe", "uniqueIdentifier": "uid"})
        self.assertEqual(self.move(3, 5, 7, properties={"nickname": ""}),
                         Movement("1", "3", Person("5", "Pilot | Joe", "uid"), True))
        self.assertIsNone(self.move(3, 5, 7))
        self.assertIsNone(self.move(3, 7, 0))
        self.assertIsNone(self.move(2, 5, 0))

    def test_names_and_ts3_import(self):
        for nick, expected in [("[XYNO] Panther | Kevin", "Kevin"), ("[Clan] Pilot / Marco", "Marco"),
                               ("[XYNO] oOschnitzelOo", "schnitzel"), ("andi_koch | ", "andi koch")]:
            self.assertEqual(automatic(nick), expected)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ini = root / "kanalansage-namen.ini"
            ini.write_text("[Personen]\n412b2f3d=@Dschoe\n612b2f3d=@Änne\n[Ansage]\nStimme=thorsina\n", encoding="utf-16")
            settings = Settings(root)
            self.assertEqual(settings.import_ts3(ini), 2)
            saved = Settings(root).data
            self.assertEqual(saved["aliases"], {"A+/=": "Dschoe", "a+/=": "Änne"})
            self.assertEqual(saved["voice"], "Thorsina")
