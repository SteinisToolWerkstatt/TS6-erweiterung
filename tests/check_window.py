import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

from app import Window
from appearance import ACCENT, BACKGROUND, FIELD, SELECTED
from settings import Settings, VOICES


class WindowTest(unittest.TestCase):
    def test_existing_profile_and_opt_in_departure(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "einstellungen.json").write_text(
                '{"voice":"Thorsten","port":5899,"aliases":{"joe":"Dschoe"},"apiKey":"test"}',
                encoding="utf-8")
            root = tk.Tk()
            self.addCleanup(root.destroy)
            root.geometry("+20000+20000")
            with patch("threading.Thread.start"):
                ui = Window(root, Settings(folder))
            root.update()
            style = ttk.Style(root)
            self.assertEqual(root.cget("background"), BACKGROUND)
            self.assertEqual(style.lookup("Treeview", "fieldbackground"), FIELD)
            self.assertEqual(style.lookup("Treeview", "background", ("selected",)), SELECTED)
            self.assertEqual(style.lookup("TCheckbutton", "indicatorbackground", ("selected",)), ACCENT)
            self.assertEqual(ui.voice.get(), "Thorsten")
            self.assertFalse(ui.departures.get())
            self.assertIn("disabled", ui.save.state())

            def widgets(parent):
                for child in parent.winfo_children():
                    yield child
                    yield from widgets(child)

            controls = list(widgets(root))
            for widget in controls:
                self.assertGreater(widget.winfo_width(), 1, str(widget))
                self.assertGreater(widget.winfo_height(), 1, str(widget))
            choice = ui.voice_box
            self.assertEqual(tuple(choice["values"]), VOICES)
            ui.language.set("Englisch")
            ui.change_language()
            self.assertEqual(ui.voice.get(), "LJ Speech")
            self.assertEqual(Settings(folder).data["language"], "en")
            ui.language.set("Deutsch")
            ui.change_language()
            self.assertEqual(ui.voice.get(), "Thorsten")
            person = {"id": 2, "channelId": 5, "properties": {"nickname": "Joe", "uniqueIdentifier": "joe"}}
            connection = {"id": 1, "clientId": 1, "status": 4,
                          "clientInfos": [{"id": 1, "channelId": 5}, person]}
            snapshot = {"type": "auth", "payload": {"connections": [connection]}}
            leave = {"type": "clientMoved", "payload": {"connectionId": 1, "clientId": 2,
                                                       "oldChannelId": 5, "newChannelId": 0}}
            def deliver(*events):
                for event in events:
                    ui.events.put((ui.revision, "event", event))
                ui.poll()

            deliver(snapshot, leave)
            self.assertTrue(ui.audio.empty())
            toggle = next(w for w in controls if isinstance(w, ttk.Checkbutton))
            toggle.invoke()
            self.assertTrue(Settings(folder).data["announceDepartures"])
            deliver(snapshot)
            ui.list.selection_set("1:2")
            root.update()
            self.assertEqual(ui.alias.get(), "Dschoe")
            ui.preview()
            name, voice, valid, departed = ui.audio.get_nowait()
            self.assertEqual((name, voice.name, valid(), departed), ("Dschoe", "Thorsten", True, False))
            deliver(leave, leave)
            name, voice, valid, departed = ui.audio.get_nowait()
            self.assertEqual((name, voice.name, valid(), departed), ("Dschoe", "Thorsten", True, True))
            self.assertTrue(ui.audio.empty())
            toggle.invoke()
            self.assertFalse(valid())
            self.assertFalse(Settings(folder).data["announceDepartures"])


if __name__ == "__main__":
    unittest.main()
