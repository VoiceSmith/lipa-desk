#!/bin/sh
# Installs (or updates) lipa.live desktop on a Mac with Apple Silicon, from the latest release on GitHub:
#   curl -fsSL https://raw.githubusercontent.com/VoiceSmith/lipa-desk/main/install.sh | sh
# It downloads the .dmg, copies the app into Applications and opens it. Run it again to update.
set -e
REPO="VoiceSmith/lipa-desk"
APP="lipa.live desktop"

say() { printf '%s\n' "$*"; }
fail() { say "lipa.live desktop: $*" >&2; exit 1; }

[ "$(uname -s)" = Darwin ] || fail "this installs the Mac app. For Windows and Linux: https://github.com/$REPO/releases/latest"
[ "$(uname -m)" = arm64 ] || fail "this Mac has an Intel chip; lipa.live desktop needs Apple Silicon (M1 or newer) for now."

DMG="${LIPA_DESK_DMG:-}"  # A .dmg already on this computer (for testing); otherwise the latest release's
WORK="$(mktemp -d)"
MOUNT="$WORK/mount"
trap 'hdiutil detach "$MOUNT" -quiet 2>/dev/null || true; rm -rf "$WORK"' EXIT

if [ -z "$DMG" ]; then
  say "Finding the latest lipa.live desktop…"
  URL="$(curl -fsSL "https://api.github.com/repos/$REPO/releases/latest" 2>/dev/null \
    | grep -o '"browser_download_url": *"[^"]*_aarch64\.dmg"' | head -n 1 | sed 's/.*"\(https[^"]*\)"/\1/')" || true
  [ -n "$URL" ] || fail "no Mac release is published yet. See https://github.com/$REPO/releases"
  say "Downloading $(basename "$URL")…"
  DMG="$WORK/lipa-desk.dmg"
  curl -fL --progress-bar "$URL" -o "$DMG"
fi

mkdir -p "$MOUNT"
hdiutil attach -readonly -nobrowse -quiet -mountpoint "$MOUNT" "$DMG" || fail "couldn't open the downloaded .dmg."
[ -d "$MOUNT/$APP.app" ] || fail "the .dmg doesn't contain $APP.app."

DEST="/Applications"
[ -w "$DEST" ] || { DEST="$HOME/Applications"; mkdir -p "$DEST"; }
osascript -e "quit app \"$APP\"" >/dev/null 2>&1 || true  # Updating: close the old one first
sleep 1
say "Installing into $DEST…"
rm -rf "$DEST/$APP.app"
ditto "$MOUNT/$APP.app" "$DEST/$APP.app"

say "Done. Opening lipa.live desktop (the first start downloads its speech models, about 0.6 GB, once)."
open "$DEST/$APP.app"
