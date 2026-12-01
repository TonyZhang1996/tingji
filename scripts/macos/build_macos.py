"""Build a local, native Apple Silicon app with the desktop speaker models."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]
FFMPEG_SHA256 = {
    "ffmpeg": "f3cc9de031a39020b7285a62667b951949a0377483b7cbf708c7126234fda34f",
    "ffprobe": "a663dbfafcd144f441834bc4af50077ccb969b635775612e5eddb6574f2caed0",
}
SPEAKER_SOURCE = "https://raw.githubusercontent.com/modelscope/3D-Speaker/065629c313eaf1a01c65c640c46d77e61e9607b4"
MODEL_SOURCE = (
    "https://www.modelscope.cn/models/iic/speech_campplus_sv_zh_en_16k-common_advanced/"
    "resolve/73001f7ab0bbf7a18739f6e0a48bc1bc74f7a271/campplus_cn_en_common.pt"
)
MODEL_SHA256 = "92f29b94e6948786a26778c9e302525d185bb08c8b9f5252ed98776902840199"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(url: str, destination: Path, *, checksum: str | None = None, member: str | None = None):
    if destination.is_file() and (checksum is None or sha256(destination) == checksum):
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temp:
        download = Path(temp) / "download"
        subprocess.run(["/usr/bin/curl", "--fail", "--silent", "--show-error", "--location",
                        "--retry", "2", "--max-time", "120", "--output", download, url], check=True)
        content = download
        if member:
            content = Path(temp) / member
            with ZipFile(download) as archive, archive.open(member) as source, content.open("wb") as target:
                shutil.copyfileobj(source, target)
        if checksum is not None and sha256(content) != checksum:
            raise RuntimeError(f"SHA-256 mismatch for {destination.name}")
        content.replace(destination)


def prepare_vendor(vendor: Path):
    for name, checksum in FFMPEG_SHA256.items():
        binary = vendor / "bin" / name
        fetch(f"https://www.osxexperts.net/{name}91arm.zip", binary, checksum=checksum, member=name)
        binary.chmod(0o755)
    speaker = vendor / "3d-speaker"
    for filename in ("LICENSE", "speakerlab/models/campplus/DTDNN.py", "speakerlab/models/campplus/layers.py"):
        fetch(f"{SPEAKER_SOURCE}/{filename}", speaker / filename)
    for package in ("speakerlab", "speakerlab/models", "speakerlab/models/campplus"):
        (speaker / package / "__init__.py").touch()
    model = speaker / "pretrained_models" / "campplus" / "campplus_cn_en_common.pt"
    fetch(MODEL_SOURCE, model, checksum=MODEL_SHA256)


def build_icon(work: Path):
    with TemporaryDirectory(dir=work) as temp:
        iconset = Path(temp) / "Tingji.iconset"
        iconset.mkdir()
        for size in (16, 32, 128, 256):
            for scale in (1, 2):
                suffix = "@2x" if scale == 2 else ""
                pixels = str(size * scale)
                subprocess.run(["/usr/bin/sips", "-z", pixels, pixels, ROOT / "assets/tingji.png",
                                "--out", iconset / f"icon_{size}x{size}{suffix}.png"],
                               check=True, stdout=subprocess.DEVNULL)
        subprocess.run(["/usr/bin/iconutil", "-c", "icns", "-o", work / "Tingji.icns", iconset], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / "work" / "macos")
    work = parser.parse_args().work_dir.resolve()
    if sys.platform != "darwin" or platform.machine() != "arm64":
        parser.error("Build with native arm64 Python on an Apple Silicon Mac.")
    prepare_vendor(work / "vendor")
    build_icon(work)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm",
                    "--workpath", work / "build", "--distpath", work / "dist",
                    ROOT / "scripts/macos/tingji.spec"], cwd=ROOT,
                   env={**os.environ, "TINGJI_MACOS_WORK": str(work)}, check=True)
    print(work / "dist" / "Tingji.app")


if __name__ == "__main__":
    main()
