#!/bin/sh
# Installs (or updates) lipa.live desk on a Mac with Apple Silicon, from the latest release on GitHub:
#   curl -fsSL https://raw.githubusercontent.com/VoiceSmith/lipa-desk/main/install.sh | sh
# It downloads the .dmg, copies the app into Applications and opens it. Run it again to update.
set -e
REPO="VoiceSmith/lipa-desk"
NAMES="lipa.live desk|lipa.live desktop"  # The app's name, then its name before 0.2.4: an update replaces either

say() { printf '%s\n' "$*"; }
fail() { say "lipa.live desk: $*" >&2; exit 1; }

[ "$(uname -s)" = Darwin ] || fail "this installs the Mac app. For Windows and Linux: https://github.com/$REPO/releases/latest"
[ "$(uname -m)" = arm64 ] || fail "this Mac has an Intel chip; lipa.live desk needs Apple Silicon (M1 or newer) for now."

DMG="${LIPA_DESK_DMG:-}"  # A .dmg already on this computer (for testing); otherwise the latest release's
WORK="$(mktemp -d)"
MOUNT="$WORK/mount"
trap 'hdiutil detach "$MOUNT" -quiet 2>/dev/null || true; rm -rf "$WORK"' EXIT

if [ -z "$DMG" ]; then
  say "Finding the latest lipa.live desk…"
  URL="$(curl -fsSL "https://api.github.com/repos/$REPO/releases/latest" 2>/dev/null \
    | grep -o '"browser_download_url": *"[^"]*_aarch64\.dmg"' | head -n 1 | sed 's/.*"\(https[^"]*\)"/\1/')" || true
  [ -n "$URL" ] || fail "no Mac release is published yet. See https://github.com/$REPO/releases"
  say "Downloading $(basename "$URL")…"
  DMG="$WORK/lipa-desk.dmg"
  curl -fL --progress-bar "$URL" -o "$DMG"
fi

mkdir -p "$MOUNT"
hdiutil attach -readonly -nobrowse -quiet -mountpoint "$MOUNT" "$DMG" || fail "couldn't open the downloaded .dmg."
BUNDLE="$(ls -d "$MOUNT"/*.app 2>/dev/null | head -n 1)"
[ -n "$BUNDLE" ] || fail "the .dmg doesn't contain the app."
APP="$(basename "$BUNDLE" .app)"

DEST="/Applications"
[ -w "$DEST" ] || { DEST="$HOME/Applications"; mkdir -p "$DEST"; }
say "Installing into $DEST…"
IFS='|'
for old in $NAMES; do  # Updating: close the old one first, under either name, and take it away
  osascript -e "quit app \"$old\"" >/dev/null 2>&1 || true
done
sleep 1
for old in $NAMES; do rm -rf "$DEST/$old.app"; done
unset IFS
ditto "$MOUNT/$APP.app" "$DEST/$APP.app"

say "Done. Opening lipa.live desk (the first start downloads its speech models, about 0.6 GB, once)."
open "$DEST/$APP.app"
