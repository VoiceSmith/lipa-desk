"""Builds the engine (src/engine) for the desktop app, on Mac, Windows or Linux: the folder src/app/src-tauri/engine/
(lipa-engine[.exe] and its libraries), which the installer carries as it is, plus the licences that ship inside it.

A folder, not one packed file: a packed file unpacks itself (about 750 MB) into a temporary folder on every start, which
is slow, and stays there whenever the engine is stopped rather than exiting by itself.

  python3 packaging/build_sidecar.py      (Apple Silicon gets the mac and smart extras, other computers cpu)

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


def main() -> None:
    folder = ROOT / ".build-venv"
    if not folder.exists():
        venv.create(folder, with_pip=True)
    py = folder / ("Scripts/python.exe" if WINDOWS else "bin/python")
    extra = "mac,smart" if MAC_ARM else "cpu"  # smart: the small models with MLX or GGUF; cpu: GGUF
    # llama.cpp's prebuilt wheels (Metal on Apple Silicon, CPU elsewhere), never built from source here
    wheels = "https://abetlen.github.io/llama-cpp-python/whl/" + ("metal" if MAC_ARM else "cpu")
    shutil.rmtree(ROOT / "build" / "lib", ignore_errors=True)  # setuptools' copy of src: keeps files that were moved or deleted
    run(py, "-m", "pip", "uninstall", "-q", "-y", "lipa-speech")  # So the engine carries only what src has now
    run(py, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--extra-index-url", wheels,
        "--only-binary", "llama-cpp-python", f"{ROOT}[{extra}]", "pyinstaller")

    collect = ["kokoro_onnx", "espeakng_loader", "language_tags", "phonemizer", "onnxruntime", "llama_cpp", "keyring", "certifi"]
    collect += ["win32ctypes"] if sys.platform == "win32" else [] if sys.platform == "darwin" else ["secretstorage", "jeepney"]
    collect += ["mlx", "mlx_whisper", "mlx_lm"] if MAC_ARM else ["faster_whisper", "ctranslate2"]
    flags = [x for name in collect for x in ("--collect-all", name)]
    # Installed by the libraries above but never loaded by the engine (checked by hearing, speaking and both brains with them
    # gone): about 0.3 GB the installer doesn't need to carry
    unused = ["torch", "tensorboard", "pyarrow", "pandas", "datasets", "cv2", "jedi", "IPython", "PIL", "sklearn",
              "gi"]  # gi: keyring's GNOME backend; Linux uses the Secret Service through secretstorage instead
    flags += [x for name in unused for x in ("--exclude-module", name)]
    if MAC_ARM:  # mlx's own libraries look for libjaccl two folders up: put a copy where the bundle looks
        mlx = run(py, "-c", "import importlib.util as u; print(u.find_spec('mlx').submodule_search_locations[0])",
                  capture_output=True).strip()
        flags += ["--add-binary", f"{mlx}/lib/libjaccl.dylib{os.pathsep}."]
    build = ROOT / "build"
    run(py, "-m", "PyInstaller", "--noconfirm", "--onedir", "--name", "lipa-engine", "--collect-data", "lipa_speech", "--collect-data", "agents", "--collect-data", "lipa_core", "--collect-submodules", "agents", "--collect-submodules", "lipa_core", *flags,
        "--copy-metadata", "lipa-speech", "--add-data", f"{ROOT / 'models' / 'models.json'}{os.pathsep}lipa_speech",
        "--distpath", ROOT / "dist", "--workpath", build, "--specpath", build, ROOT / "packaging" / "entry.py", cwd=ROOT)

    out = TAURI / "engine"
    shutil.rmtree(out, ignore_errors=True)
    for old in (TAURI / "target").glob("*/engine"):  # The app's own copies: it adds new files there but never removes old ones
        shutil.rmtree(old, ignore_errors=True)
    # Real files, not links: the installer copies links as separate files, which would leave libmlx.dylib in two places
    shutil.copytree(ROOT / "dist" / "lipa-engine", out, symlinks=False)
    if MAC_ARM:  # mlx finds its GPU kernels next to libmlx.dylib (the one in _internal); moved, so the 214 MB isn't there twice
        shutil.move(out / "_internal" / "mlx" / "lib" / "mlx.metallib", out / "_internal" / "mlx.metallib")
    shutil.rmtree(TAURI / "binaries", ignore_errors=True)  # The packed engine of earlier versions
    print(f"Built {out}", flush=True)

    # The licences that ship inside the installer: ours, and every bundled library's (needs cargo for the Rust part)
    notices = TAURI / "notices"
    notices.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "LICENSE", notices / "LICENSE.txt")
    run(py, ROOT / "packaging" / "notices.py", notices / "THIRD-PARTY-NOTICES.txt", TAURI)


if __name__ == "__main__":
    main()
