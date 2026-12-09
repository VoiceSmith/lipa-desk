"""Writes THIRD-PARTY-NOTICES.txt for the installers: the licence texts of every Python package bundled into the engine and
every Rust crate in the app, read from the packages themselves. Run with the build environment's Python (build_sidecar.py).

  python packaging/notices.py <out file> <src-tauri folder>
"""
import json
import subprocess
import sys
from importlib import metadata
from pathlib import Path

NAMES = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "AUTHORS")
SKIP = {"lipa-speech", "pip", "setuptools", "wheel", "pyinstaller", "pyinstaller-hooks-contrib", "altgraph", "macholib", "packaging"}
ESPEAK = """espeak-ng (inside espeakng-loader): GNU General Public License v3.0 or later.
Kokoro uses it to turn text into sounds. Source: https://github.com/espeak-ng/espeak-ng
The full GPL-3.0 text is in this app's LICENSE file (lipa.live desktop is under the same licence)."""


def is_licence(name: str) -> bool:
    return name.upper().replace(".", "-").split("-")[0] in NAMES


def python_part() -> list:
    out = []
    for dist in sorted(metadata.distributions(), key=lambda d: (d.metadata["Name"] or "").lower()):
        name = dist.metadata["Name"] or ""
        if name.lower() in SKIP:
            continue
        kind = dist.metadata.get("License-Expression") or dist.metadata.get("License") or ""
        kind = kind if len(kind) < 80 else ""
        texts = []
        for f in dist.files or []:
            if is_licence(Path(str(f)).name):
                try:
                    texts.append(Path(dist.locate_file(f)).read_text(encoding="utf-8", errors="replace").strip())
                except OSError:
                    pass
        text = "\n\n".join(dict.fromkeys(t for t in texts if t))
        out.append(f"{name} {dist.version}" + (f" ({kind})" if kind else "") + "\n\n"
                   + (text or f"See the package's licence: https://pypi.org/project/{name}"))
    return out


def rust_part(tauri: Path) -> list:
    try:
        meta = json.loads(subprocess.run(["cargo", "metadata", "--format-version", "1", "--locked"], cwd=tauri, capture_output=True,
                                         check=True, encoding="utf-8").stdout)  # Not the Windows code page
    except (OSError, subprocess.CalledProcessError) as e:
        return [f"(Rust crates could not be listed here: {e})"]
    out = []
    for pkg in sorted(meta["packages"], key=lambda p: p["name"]):
        if pkg["name"] == "lipa-live-desktop":
            continue
        folder = Path(pkg["manifest_path"]).parent
        files = [f for f in folder.iterdir() if f.is_file() and is_licence(f.name)]
        texts = "\n\n".join(dict.fromkeys(f.read_text(encoding="utf-8", errors="replace").strip() for f in sorted(files)))
        out.append(f"{pkg['name']} {pkg['version']} ({pkg.get('license') or 'see its source'})\n\n"
                   + (texts or f"https://crates.io/crates/{pkg['name']}"))
    return out


def main() -> None:
    out_file, tauri = Path(sys.argv[1]), Path(sys.argv[2])
    rule = "\n\n" + "=" * 78 + "\n\n"
    parts = ["lipa.live desktop includes the software below. Each keeps its own licence, given here in full.", ESPEAK]
    parts += python_part() + rust_part(tauri)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(rule.join(parts) + "\n", encoding="utf-8")
    print(f"Wrote {out_file} ({len(parts) - 2} packages)")


if __name__ == "__main__":
    main()
