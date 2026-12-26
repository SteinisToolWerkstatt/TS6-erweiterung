import json
import shutil
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path


@dataclass(frozen=True)
class Voice:
    name: str
    language: str
    model: Path
    rate: int
    variant: str = ""


BUILTINS = (
    Voice("Karlsson", "de", Path("stimmen/karlsson.onnx"), 16000),
    Voice("Karlssina", "de", Path("stimmen/karlsson.onnx"), 16000, "Karlssina"),
    Voice("Thorsten", "de", Path("voice.onnx"), 22050),
    Voice("Thorsina", "de", Path("voice.onnx"), 22050, "Thorsina"),
    Voice("LJ Speech", "en", Path("stimmen/en_US-ljspeech-medium.onnx"), 22050),
)
LANGUAGES = {"de": "Deutsch", "en": "Englisch"}


def read_voice(model, name):
    config = model.with_suffix(".onnx.json")
    if not config.is_file():
        raise ValueError("Die zugehörige .onnx.json muss neben der .onnx-Datei liegen.")
    try:
        data = json.loads(config.read_text(encoding="utf-8-sig"))
        language = ((data.get("language") or {}).get("code") or data["espeak"]["voice"])
        language = language.lower().replace("_", "-").split("-")[0]
        rate = data["audio"]["sample_rate"]
        if type(rate) is not int or not 8000 <= rate <= 96000:
            raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError) as err:
        raise ValueError("Die Datei enthält keine gültige Piper-Stimmenkonfiguration.") from err
    if language not in LANGUAGES:
        raise ValueError("Für die Ansagen bitte eine deutsche oder englische Piper-Stimme wählen.")
    return Voice(name + " (lokal)", language, model, rate)


def available(folder):
    voices = list(BUILTINS)
    for model in sorted(folder.glob("*/*/voice.onnx")):
        if model.parent.name.startswith("."):
            continue
        try:
            voices.append(read_voice(model, model.parent.name))
        except (OSError, ValueError):
            continue
    return voices


def install(source, folder, try_voice):
    source = Path(source)
    if source.suffix.lower() != ".onnx" or source.stem.startswith(".") or not source.is_file():
        raise ValueError("Bitte eine Piper-Stimme als .onnx-Datei auswählen.")
    voice = read_voice(source, source.stem)
    parent = folder / voice.language
    parent.mkdir(parents=True, exist_ok=True)
    target = parent / source.stem
    if target.exists():
        raise ValueError("Eine Stimme dieses Namens ist für diese Sprache bereits importiert.")
    # Validate the copied pair with the bundled Piper before making it visible.
    with tempfile.TemporaryDirectory(dir=parent, prefix=".import-") as tmp:
        stage = Path(tmp) / "stimme"
        stage.mkdir()
        model = stage / "voice.onnx"
        shutil.copyfile(source, model)
        shutil.copyfile(source.with_suffix(".onnx.json"), model.with_suffix(".onnx.json"))
        copied = read_voice(model, source.stem)
        try_voice(copied)
        stage.rename(target)
    return replace(copied, model=target / "voice.onnx")
