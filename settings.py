import configparser
import json
import os
import tempfile
from pathlib import Path

from channel import clean
from voices import BUILTINS, LANGUAGES

VOICES = tuple(voice.name for voice in BUILTINS if voice.language == "de")


def config_home():
    base = os.getenv("APPDATA") if os.name == "nt" else os.getenv("XDG_CONFIG_HOME")
    return (Path(base) if base else Path.home() / ".config") / "TS6-Kanalansage"


class Settings:
    def __init__(self, folder):
        self.folder = folder
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.file = folder / "einstellungen.json"
        self.data = {"voice": VOICES[0], "aliases": {}, "port": 5899, "apiKey": "",
                     "announceDepartures": False, "language": "de", "englishVoice": "LJ Speech"}
        if self.file.exists():
            self.data.update(json.loads(self.file.read_text(encoding="utf-8")))
        if self.data["language"] not in LANGUAGES:
            self.data["language"] = "de"

    def save(self):
        fd, temp = tempfile.mkstemp(dir=self.folder)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, self.file)
        finally:
            Path(temp).unlink(missing_ok=True)

    def import_ts3(self, filename):
        raw = Path(filename).read_bytes()
        cfg = configparser.ConfigParser(interpolation=None)
        cfg.read_string(raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"))
        aliases = {}
        for key, value in cfg.items("Personen") if cfg.has_section("Personen") else ():
            try:
                uid = bytes.fromhex(key).decode("utf-8")
            except (ValueError, UnicodeError):
                continue
            if uid and value.startswith("@") and clean(value[1:]):
                aliases[uid] = clean(value[1:])
        self.data["aliases"].update(aliases)
        voice = cfg.get("Ansage", "Stimme", fallback="").capitalize()
        if voice in VOICES:
            self.data["voice"] = voice
            self.data["language"] = "de"
        self.save()
        return len(aliases)
