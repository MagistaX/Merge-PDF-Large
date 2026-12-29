# SPDX-License-Identifier: GPL-3.0-only
"""Build the portable archive from this checkout and pinned Windows packages."""

import hashlib
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = "https://releases.astral.sh/github/python-build-standalone/releases/download/20261211/cpython-3.12.16%2B20261211-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"
SHA = "7e10570ab4d0c7b21560f86ddf8b2214f4192a9ec4428c57b8250adab68755cd"


def build():
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        runtime = tmp / "runtime.tar.gz"
        urllib.request.urlretrieve(URL, runtime)
        if hashlib.sha256(runtime.read_bytes()).hexdigest() != SHA:
            raise ValueError("Unexpected runtime checksum")
        with tarfile.open(runtime) as tf:
            tf.extractall(tmp, filter="data")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "download",
                "--only-binary=:all:",
                "--platform",
                "win_amd64",
                "--python-version",
                "3.12",
                "--implementation",
                "cp",
                "--abi",
                "cp312",
                "--require-hashes",
                "--no-deps",
                "-r",
                str(ROOT / "windows.lock"),
                "-d",
                str(tmp),
            ],
            check=True,
        )
        for whl in tmp.glob("*.whl"):
            with zipfile.ZipFile(whl) as wheel:
                wheel.extractall(tmp / "packages")
        target = out / "Folio-v1.1.3-Win64.zip"
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for base in (ROOT, tmp):
                for f in base.rglob("*"):
                    relative = f.relative_to(base)
                    if set(relative.parts) & {
                        ".git",
                        ".venv",
                        "__pycache__",
                        "dist",
                        ".ruff_cache",
                        ".pytest_cache",
                    }:
                        continue
                    if base == tmp and relative.parts[0] not in ("python", "packages"):
                        continue
                    if base == ROOT and relative.parts[0] not in (
                        "assets",
                        "tests",
                        ".github",
                        "app.py",
                        "engine.py",
                        "setup_local.py",
                        "preview.py",
                        "Start.bat",
                        "requirements.txt",
                        "windows.lock",
                        "build.py",
                        "README.md",
                        "LICENSE",
                        "THIRD_PARTY_NOTICES.md",
                        "CHANGELOG.md",
                        "QUICKSTART.txt",
                        ".gitignore",
                    ):
                        continue
                    if f.is_file():
                        archive.write(f, Path("Folio") / relative)
        print(target)


if __name__ == "__main__":
    build()
