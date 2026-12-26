"""Check arrival and departure speech from the installed application without using speakers."""
from pathlib import Path
import sys
import wave
from array import array

samples = {}
for voice, rate in [("Karlsson", 16000), ("Karlssina", 16000), ("Thorsten", 22050), ("Thorsina", 22050), ("LJ Speech", 22050)]:
    with wave.open(str(Path(sys.argv[1]) / (voice + ".wav")), "rb") as wav:
        assert wav.getframerate() == rate and wav.getnchannels() == 1 and wav.getsampwidth() == 2, voice
        assert rate // 3 < wav.getnframes() < 15 * rate, voice
        pcm = array("h", wav.readframes(wav.getnframes()))
        assert max(pcm) - min(pcm) > 1024, voice
        samples[voice] = pcm
    with wave.open(str(Path(sys.argv[1]) / (voice + "-Abgang.wav")), "rb") as wav:
        assert wav.getframerate() == rate and wav.getnchannels() == 1 and wav.getsampwidth() == 2, voice
        assert rate // 3 < wav.getnframes() < 15 * rate, voice
        departure = array("h", wav.readframes(wav.getnframes()))
        assert max(departure) - min(departure) > 1024 and pcm != departure, voice
assert samples["Karlsson"] != samples["Karlssina"] and samples["Thorsten"] != samples["Thorsina"]
print("Fünf installierte Stimmen haben Beitritt und Abgang vertont.")
