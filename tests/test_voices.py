import json
import tempfile
import unittest
from pathlib import Path

from speech import announcement
from voices import available, install


class VoiceTest(unittest.TestCase):
    def test_import_persists_only_after_successful_trial(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "eigene Stimmen"
            src = Path(tmp) / "Eigene Stimme.onnx"
            src.write_bytes(b"test model")
            with self.assertRaises(ValueError):
                install(src, folder, self.fail)
            src.with_suffix(".onnx.json").write_text(json.dumps({
                "audio": {"sample_rate": 16000}, "language": {"code": "en_GB"}}))
            def reject(voice):
                raise ValueError("Piper")
            with self.assertRaises(ValueError):
                install(src, folder, reject)
            self.assertEqual(len(available(folder)), 5)
            voice = install(src, folder, lambda v: self.assertTrue(v.model.exists()))
            self.assertIn(voice, available(folder))
            self.assertEqual((voice.rate, voice.language), (16000, "en"))
            with self.assertRaises(ValueError):
                install(src, folder, self.fail)
            src.unlink()
            self.assertTrue(voice.model.exists())

    def test_phrases(self):
        self.assertEqual(announcement("Marco", "en", False), "Marco joined.")
        self.assertEqual(announcement("Marco", "en", True), "Marco left.")
        self.assertEqual(announcement("Joe", "de", True), "Joe hat den Kanal verlassen.")
