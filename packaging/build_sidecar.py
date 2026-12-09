"""Builds the engine (src/engine) as one program for the desktop app (Tauri's sidecar), on Mac, Windows or Linux:
src/app/src-tauri/binaries/lipa-engine-<target>[.exe], plus the licences that ship inside the installer.

  python3 packaging/build_sidecar.py      (Apple Silicon gets the mac extra, other computers cpu)

The models are not in it: the app downloads them on first start (models/models.json, which is bundled).
"""
import os
import platform
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAURI = ROOT / "src" / "app" / "src-tauri"
WINDOWS = os.name == "nt"
MAC_ARM = sys.platform == "darwin" and platform.machine() == "arm64"


def run(*args, **kw) -> str:
    print("+", " ".join(str(a) for a in args), flush=True)
    return subprocess.run([str(a) for a in args], check=True, encoding="utf-8", errors="replace", **kw).stdout or ""


def target() -> str:
    try:
        out = run("rustc", "-vV", capture_output=True)
        return next(line.split(": ", 1)[1] for line in out.splitlines() if line.startswith("host: "))
    except (OSError, subprocess.CalledProcessError, StopIteration):
        return "aarch64-apple-darwin" if MAC_ARM else f"{platform.machine()}-unknown"  # No Rust yet


def main() -> None:
    folder = ROOT / ".build-venv"
    if not folder.exists():
        venv.create(folder, with_pip=True)
    py = folder / ("Scripts/python.exe" if WINDOWS else "bin/python")
    extra = "mac" if MAC_ARM else "cpu"
    run(py, "-m", "pip", "install", "-q", "--disable-pip-version-check", f"{ROOT}[{extra}]", "pyinstaller")

    collect = ["kokoro_onnx", "espeakng_loader", "language_tags", "phonemizer", "onnxruntime"]
    collect += ["mlx", "mlx_whisper"] if MAC_ARM else ["faster_whisper", "ctranslate2"]
    flags = [x for name in collect for x in ("--collect-all", name)]
    if MAC_ARM:  # mlx's own libraries look for libjaccl two folders up: put a copy where the bundle looks
        mlx = run(py, "-c", "import importlib.util as u; print(u.find_spec('mlx').submodule_search_locations[0])",
                  capture_output=True).strip()
        flags += ["--add-binary", f"{mlx}/lib/libjaccl.dylib{os.pathsep}."]
    build = ROOT / "build"
    run(py, "-m", "PyInstaller", "--noconfirm", "--onefile", "--name", "lipa-engine", "--collect-data", "lipa_speech", *flags,
        "--copy-metadata", "lipa-speech", "--add-data", f"{ROOT / 'models' / 'models.json'}{os.pathsep}lipa_speech",
        "--exclude-module", "torch", "--exclude-module", "tensorboard",
        "--distpath", ROOT / "dist", "--workpath", build, "--specpath", build, ROOT / "packaging" / "entry.py", cwd=ROOT)

    exe = ".exe" if WINDOWS else ""
    out = TAURI / "binaries" / f"lipa-engine-{target()}{exe}"
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "dist" / f"lipa-engine{exe}", out)
    print(f"Built {out}", flush=True)

    # The licences that ship inside the installer: ours, and every bundled library's (needs cargo for the Rust part)
    notices = TAURI / "notices"
    notices.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "LICENSE", notices / "LICENSE.txt")
    run(py, ROOT / "packaging" / "notices.py", notices / "THIRD-PARTY-NOTICES.txt", TAURI)


if __name__ == "__main__":
    main()
