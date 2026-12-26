import hashlib
from pathlib import Path
import shutil
import tarfile

root = Path(__file__).resolve().parents[1]
folder = root / "dist" / "TS6-Kanalansage"
shutil.copyfile(root / "packaging/linux-uninstall.sh", folder / "entfernen")
(folder / "entfernen").chmod(0o755)
data = root / "build" / "linux-paket.tar.gz"
with tarfile.open(data, "w:gz", compresslevel=4) as archive:
    archive.add(folder, arcname=folder.name)
with data.open("rb") as f:
    digest = hashlib.file_digest(f, "sha256").hexdigest()
header = (root / "packaging/linux-install.sh").read_text().replace("PAYLOAD_SHA256", digest)
target = root / "release" / "TS6-Kanalansage-0.1.0-beta.4-Linux-x86_64.run"
target.parent.mkdir(exist_ok=True)
with target.open("wb") as out, data.open("rb") as source:
    out.write((header.rstrip() + "\n").encode())
    shutil.copyfileobj(source, out)
target.chmod(0o755)
