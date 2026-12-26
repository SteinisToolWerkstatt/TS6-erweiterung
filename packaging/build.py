"""Build a standalone desktop installation tree using released Piper and XYNO voice assets."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
BIN = ROOT / "dist" / "TS6-Kanalansage"
WORLD = "c794856b537758a3d300757db2e5e31685a822c2"
TS3 = "https://github.com/SteinisToolWerkstatt/TS3-erweiterung/releases/download/v0.6.0/TS3-Kanalansage-0.6.0-Win64.ts3_plugin"
MODELS = {
    "voice.onnx": "7e64762d8e5118bb578f2eea6207e1a35a8e0c30595010b666f983fc87bb7819",
    "voice.onnx.json": "974adee790533adb273a1ac88f49027d2a1b8f0f2cf4905954a4791e79264e85",
    "stimmen/karlsson.onnx": "f9793bf7e461a472b3916cf260774bfc9812e9eb72601b147ed649d01064e8fe",
    "stimmen/karlsson.onnx.json": "3b2095adbfeede316f22007a0a09d4bfc25514b7189850740b06800a6cfb9838",
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def asset(name, url, sha=None):
    target = BUILD / "downloads" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        for attempt in range(3):
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "TS6-Kanalansage-Build"})
                with urllib.request.urlopen(request, timeout=180) as src, target.with_suffix(".part").open("wb") as out:
                    shutil.copyfileobj(src, out)
                target.with_suffix(".part").replace(target)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
    if sha and digest(target) != sha:
        raise ValueError(f"Unerwartete Prüfsumme: {name}")
    return target


def populate_voices(folder):
    archive = Path(os.environ["TS3_ASSET"]) if "TS3_ASSET" in os.environ else asset("voices.zip", TS3)
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            prefix = "plugins/kanalansage/"
            if entry.is_dir() or not entry.filename.startswith(prefix):
                continue
            name = entry.filename[len(prefix):]
            if ".." in Path(name).parts or Path(name).is_absolute():
                raise ValueError(name)
            if name not in MODELS and not name.startswith("lizenzen/"):
                continue
            dst = folder / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            with z.open(entry) as src, dst.open("wb") as out:
                shutil.copyfileobj(src, out)
    for name, sha in MODELS.items():
        if digest(folder / name) != sha:
            raise ValueError(name)
    base = ("https://huggingface.co/rhasspy/piper-voices/resolve/"
            "bae641dcb5a608cff81ccaf7ff018baaca1a33e1/en/en_US/ljspeech/medium/")
    model = "en_US-ljspeech-medium.onnx"
    checksum = "6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22"
    for name in (model, model + ".json"):
        shutil.copyfile(asset(name, base + name, checksum if name == model else None), folder / "stimmen" / name)
    shutil.copyfile(asset("LJ-Speech-MODEL_CARD.txt", base + "MODEL_CARD"), folder / "lizenzen/LJ-Speech.txt")


def runtime(folder):
    base = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/"
    if os.name == "nt":
        path = asset("piper.zip", base + "piper_windows_amd64.zip",
                     "f3c58906402b24f3a96d92145f58acba6d86c9b5db896d207f78dc80811efcea")
        with zipfile.ZipFile(path) as z:
            z.extractall(BUILD / "piper-win")
        source = BUILD / "piper-win" / "piper"
    else:
        path = asset("piper-linux.tar.gz", base + "piper_linux_x86_64.tar.gz")
        with tarfile.open(path) as z:
            z.extractall(BUILD / "piper-linux", filter="data")
        source = BUILD / "piper-linux" / "piper"
    shutil.copytree(source, folder, symlinks=True, dirs_exist_ok=True)


def converter(folder):
    path = asset("world.zip", f"https://codeload.github.com/mmorise/World/zip/{WORLD}",
                 "d729f7ce3db8dd8f471eb270b02df9430b5493623e0ff72e00bfc28fffecfe29")
    with zipfile.ZipFile(path) as z:
        z.extractall(BUILD / "world")
    source = BUILD / "world" / ("World-" + WORLD) / "src"
    dest = BUILD / "native"
    subprocess.run(["cmake", "-S", str(ROOT / "native"), "-B", str(dest),
                    "-DWORLD_SRC=" + str(source), "-DCMAKE_BUILD_TYPE=Release"], check=True)
    subprocess.run(["cmake", "--build", str(dest), "--config", "Release", "--parallel", "3"], check=True)
    name = "stimmvariante.exe" if os.name == "nt" else "stimmvariante"
    shutil.copy2(next(dest.rglob(name)), folder / name)


if __name__ == "__main__":
    os.chdir(ROOT)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed",
                    "--name", "TS6-Kanalansage", "app.py"], check=True)
    speech = BIN / "speech"
    speech.mkdir(exist_ok=True)
    populate_voices(speech)
    runtime(speech)
    converter(speech)
    shutil.copy2(ROOT / "README.md", BIN / "Anleitung.md")
