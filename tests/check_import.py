"""Exercise the Alan import with the Piper runtime shipped in the Linux installer."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from speech import render
from voices import available, install

MODEL = "en_GB-alan-medium.onnx"
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_GB/alan/medium/"
DIGESTS = {
    MODEL: "0a309668932205e762801f1efc2736cd4b0120329622adf62be09e56339d3330",
    MODEL + ".json": "c0f0d124e5895c00e7c03b35dcc8287f319a6998a365b182deb5c8e752ee8c1e",
}


def main(runtime):
    def trial(voice, departed=False):
        try:
            rate, pcm = render("Max", voice, runtime, departed=departed)
        except subprocess.CalledProcessError as err:
            print(err.stderr.decode("utf-8", "replace"), file=sys.stderr)
            raise
        assert rate == 22050 and len(pcm) > rate // 2 and any(pcm)

    with tempfile.TemporaryDirectory(prefix="Alan import ") as tmp:
        folder = Path(tmp)
        for name, digest in DIGESTS.items():
            path = folder / name
            with urlopen(BASE + name, timeout=90) as response, path.open("wb") as out:
                shutil.copyfileobj(response, out)
            with path.open("rb") as source:
                assert hashlib.file_digest(source, "sha256").hexdigest() == digest, name
        profile = folder / "Stimmen im Profil"
        voice = install(folder / MODEL, profile, trial)
        assert voice in available(profile) and voice.language == "en"
        trial(voice, departed=True)
        print("Alan: Importprobe, gespeichertes Modell und Abgang erfolgreich.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
