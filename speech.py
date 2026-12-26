import os
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

from channel import clean
from settings import VOICES


def data_root():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "speech"
    return Path(__file__).resolve().parent / "build" / "speech"


def render(name, voice, folder=None, *, departed=False):
    if voice not in VOICES or not clean(name):
        raise ValueError("Rufname oder Stimme ungültig.")
    folder = folder or data_root()
    win = os.name == "nt"
    low = voice.startswith("Karl")
    rate = 16000 if low else 22050
    model = "stimmen/karlsson.onnx" if low else "voice.onnx"
    env = os.environ.copy()
    # Discard the PyInstaller loader path in child processes. Each tool uses its own libraries.
    if not win:
        env["LD_LIBRARY_PATH"] = str(folder)
    flags = subprocess.CREATE_NO_WINDOW if win else 0
    args = [str(folder / ("piper.exe" if win else "piper")), "--quiet", "--model", model,
            "--espeak_data", "espeak-ng-data", "--output_raw"]
    phrase = clean(name) + (" hat den Kanal verlassen." if departed else " ist da.")
    pcm = subprocess.run(args, cwd=folder, env=env, input=(phrase + "\n").encode(),
                         capture_output=True, timeout=40, check=True, creationflags=flags).stdout
    if not pcm or len(pcm) % 2:
        raise ValueError("Piper hat keine gültigen Audiodaten geliefert.")
    if voice in ("Karlssina", "Thorsina"):
        args = [str(folder / ("stimmvariante.exe" if win else "stimmvariante")), voice]
        pcm = subprocess.run(args, cwd=folder, env=env, input=pcm, capture_output=True,
                             timeout=40, check=True, creationflags=flags).stdout
    return rate, pcm


def write_wav(path, rate, pcm):
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        w.writeframes(pcm)


def play(rate, pcm):
    with tempfile.TemporaryDirectory(prefix="kanalansage-") as tmp:
        path = Path(tmp) / "ansage.wav"
        write_wav(path, rate, pcm)
        if os.name == "nt":
            import winsound
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_NODEFAULT)
            return
        env = os.environ.copy()
        env["LD_LIBRARY_PATH"] = env.get("LD_LIBRARY_PATH_ORIG", "")
        for name in ("paplay", "pw-play", "aplay"):
            program = shutil.which(name)
            if program and subprocess.run([program, str(path)], env=env, timeout=40,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
                return
        raise RuntimeError("Audioausgabe fehlgeschlagen. Bitte paplay, pw-play oder aplay und das Ausgabegerät prüfen.")
