#!/bin/sh
# Alternative Drive in one line (macOS and Linux):
#
#   curl -fsSL https://ashiqurrahmananik.github.io/alternative-drive/install.sh | sh
#
# Clones the repository into ./alternative-drive (or $ALTDRIVE_DIR) and runs
# scripts/install.sh: the Python brain in .venv, plus the app on macOS or the
# Rust client on Linux. Needs git, Python 3.11+ (or uv) and, for the Linux
# client, Rust via rustup. Never uses sudo and never asks for a key.
#
# Optional settings (environment):
#   ALTDRIVE_DIR    where to clone (default: alternative-drive)
#   ALTDRIVE_REPO   clone this URL instead (mirrors, tests)
set -eu

REPO=${ALTDRIVE_REPO:-https://github.com/ashiqurrahmananik/alternative-drive.git}
DIR=${ALTDRIVE_DIR:-alternative-drive}

fail() {
  printf 'error: %s\n' "$*" >&2
  exit 1
}

command -v git >/dev/null 2>&1 || fail "git is required to download Alternative Drive"
command -v curl >/dev/null 2>&1 || true

if [ -d "$DIR/.git" ]; then
  say() { printf '%s\n' "$*"; }
  say "Updating $DIR"
  git -C "$DIR" pull --ff-only || fail "could not update $DIR; move it away or set ALTDRIVE_DIR"
else
  say() { printf '%s\n' "$*"; }
  say "Downloading Alternative Drive into $DIR"
  git clone --depth 1 "$REPO" "$DIR" || fail "could not clone $REPO"
fi

cd "$DIR"
exec sh scripts/install.sh "$@"
