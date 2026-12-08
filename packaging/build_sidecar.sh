#!/bin/sh
# Builds the engine (src/engine) as one program for the desktop app (Tauri's sidecar): src/app/src-tauri/binaries/lipa-engine-<target>[.exe].
# Run from anywhere: sh packaging/build_sidecar.sh   (Apple Silicon gets the mac extra, other computers cpu)
# The models are not in it: the app downloads them on first start (models/models.json, which is bundled).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
OUT="$ROOT/src/app/src-tauri/binaries"
PY=python3 BIN=bin EXE=""
case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) PY=python BIN=Scripts EXE=.exe ;; esac
EXTRA=cpu
[ "$(uname -s)-$(uname -m)" = "Darwin-arm64" ] && EXTRA=mac
TARGET="$(rustc -vV 2>/dev/null | sed -n 's/^host: //p')"
[ -n "$TARGET" ] || TARGET="$(uname -m | sed 's/arm64/aarch64/')-apple-darwin"  # No Rust yet: this Mac's own

"$PY" -m venv "$ROOT/.build-venv"
VENV="$ROOT/.build-venv/$BIN"
"$VENV/python" -m pip install -q --disable-pip-version-check "$ROOT[$EXTRA]" pyinstaller
COLLECT="--collect-all kokoro_onnx --collect-all espeakng_loader --collect-all language_tags --collect-all phonemizer --collect-all onnxruntime"
if [ "$EXTRA" = mac ]; then
  # mlx's own libraries look for libjaccl two folders up: put a copy where the bundle looks
  MLX="$("$VENV/python" -c 'import importlib.util as u; print(u.find_spec("mlx").submodule_search_locations[0])')"
  COLLECT="$COLLECT --collect-all mlx --collect-all mlx_whisper --add-binary $MLX/lib/libjaccl.dylib:."
else COLLECT="$COLLECT --collect-all faster_whisper --collect-all ctranslate2"; fi
cd "$ROOT"
SEP=:; [ "$EXE" = .exe ] && SEP=";"
# shellcheck disable=SC2086
"$VENV/python" -m PyInstaller --noconfirm --onefile --name lipa-engine --collect-data lipa_speech $COLLECT --copy-metadata lipa-speech \
  --add-data "$ROOT/models/models.json${SEP}lipa_speech" --exclude-module torch --exclude-module tensorboard \
  --distpath "$ROOT/dist" --workpath "$ROOT/build" --specpath "$ROOT/build" "$HERE/entry.py"
mkdir -p "$OUT"
cp "$ROOT/dist/lipa-engine$EXE" "$OUT/lipa-engine-$TARGET$EXE"
echo "Built $OUT/lipa-engine-$TARGET$EXE"
# The licences that ship inside the installer: ours, and every bundled library's (needs cargo for the Rust part)
NOTICES="$ROOT/src/app/src-tauri/notices"
mkdir -p "$NOTICES"
cp "$ROOT/LICENSE" "$NOTICES/LICENSE.txt"
"$VENV/python" "$HERE/notices.py" "$NOTICES/THIRD-PARTY-NOTICES.txt" "$ROOT/src/app/src-tauri"
