#!/bin/sh
# From a fresh clone to a working Alternative Drive on macOS or Linux:
#
#   scripts/install.sh            macOS: brain in .venv + AlternativeDrive.app
#                                 Linux: brain in .venv + altdrive-linux client
#   scripts/install.sh --debug    faster debug build of the app or client
#   scripts/install.sh --brain    only the Python brain (no Swift or Rust build)
#   scripts/install.sh --open     macOS: open AlternativeDrive.app when done
#   scripts/install.sh --pipewire Linux: build the client with PipeWire capture
#
# Needs macOS 14+ with the Command Line Tools (Swift 6) or Linux x86_64 with
# Rust 1.85+ (rustup), and Python 3.11+ (or uv, which fetches Python for you).
# Installs pinned dependencies only, into .venv inside this folder. On macOS
# it writes one small file that tells the app where its brain lives:
# ~/Library/Application Support/AlternativeDrive/brain.json.
# On Windows run scripts\install.ps1 in PowerShell instead.
# Nothing is installed system-wide and no key is asked for here.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

OS="$(uname -s)"
case "$OS" in
  Darwin) PLATFORM=macos ;;
  Linux) PLATFORM=linux ;;
  *) echo "error: unsupported OS '$OS'. On Windows run scripts\\install.ps1 in PowerShell." >&2; exit 1 ;;
esac

APP_BUILD=1
OPEN=0
PIPEWIRE=0
for arg in "$@"; do
  case "$arg" in
    --debug) ALTDRIVE_CONFIG=debug; export ALTDRIVE_CONFIG ;;
    --brain) APP_BUILD=0 ;;
    --open) OPEN=1 ;;
    --pipewire) PIPEWIRE=1 ;;
    -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg (see --help)"; exit 2 ;;
  esac
done

step() { printf '\n==> %s\n' "$1"; }
fail() { printf '\nerror: %s\n' "$1" >&2; exit 1; }
START=$(date +%s)

if [ "$PLATFORM" = macos ] && [ "$APP_BUILD" = 1 ]; then
  MACOS_MAJOR=$(sw_vers -productVersion | cut -d. -f1)
  [ "$MACOS_MAJOR" -ge 14 ] || fail "Alternative Drive needs macOS 14 or newer (this Mac has $(sw_vers -productVersion))."
fi

# ---------------------------------------------------------------- Python brain
step "Python brain (.venv)"
VENV="$ROOT/.venv"
UV="$(command -v uv || true)"
pick_python() {
  for name in python3.13 python3.12 python3.11 python3; do
    p="$(command -v "$name" || true)"
    [ -n "$p" ] || continue
    if "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
      echo "$p"; return 0
    fi
  done
  return 1
}
if [ ! -x "$VENV/bin/python" ] || ! "$VENV/bin/python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
  rm -rf "$VENV"
  if [ -n "$UV" ]; then
    # On-device speech has no wheels for 3.14 yet: prefer 3.12 or 3.13 if one is here.
    "$UV" venv --quiet --no-python-downloads --python ">=3.12,<3.14" "$VENV" 2>/dev/null \
      || "$UV" venv --quiet --python ">=3.11" "$VENV"
  else
    PY="$(pick_python)" || fail "Python 3.11 or newer is missing. Install uv (https://docs.astral.sh/uv/) or Python 3.11+ from your package manager."
    "$PY" -m venv "$VENV"
  fi
fi
echo "    $("$VENV/bin/python" --version) at $VENV"
# On-device speech (the local-stt extra, pinned in pyproject.toml) is installed
# here when this Python has its wheels (3.12 or 3.13). Nothing installs Python
# packages later: Settings > Voice only downloads the model files.
TARGET="$ROOT"
if "$VENV/bin/python" -c 'import sys; sys.exit(0 if (3, 12) <= sys.version_info[:2] < (3, 14) else 1)' 2>/dev/null; then
  TARGET="$ROOT[local-stt]"
fi
if [ -n "$UV" ]; then
  "$UV" pip install --quiet --python "$VENV/bin/python" -e "$TARGET"
else
  "$VENV/bin/python" -m pip install --quiet --disable-pip-version-check -e "$TARGET"
fi
"$VENV/bin/python" -m altdrive.cli --version >/dev/null || fail "the brain did not import; see the pip output above"
echo "    brain installed (pinned dependencies)"

# ---------------------------------------------------------------- macOS app
if [ "$PLATFORM" = macos ]; then
  # Tell the app where its brain is. Paths only, never keys.
  SUPPORT="$HOME/Library/Application Support/AlternativeDrive"
  mkdir -p "$SUPPORT"
  "$VENV/bin/python" -c 'import json, sys; json.dump({"python": sys.argv[1], "root": sys.argv[2]}, open(sys.argv[3], "w"), indent=2)' \
    "$VENV/bin/python" "$ROOT" "$SUPPORT/brain.json"
  echo "    recorded in $SUPPORT/brain.json"
  if [ "$APP_BUILD" = 1 ]; then
    step "AlternativeDrive.app (Swift)"
    command -v swift >/dev/null 2>&1 || fail "Swift is missing. Install the Command Line Tools: xcode-select --install"
    SWIFT_VERSION=$(swift --version 2>/dev/null | sed -n 's/.*Swift version \([0-9]*\)\..*/\1/p' | head -1)
    [ "${SWIFT_VERSION:-0}" -ge 6 ] || fail "Swift 6 or newer is needed (found: $(swift --version 2>&1 | head -1)). Update the Command Line Tools."
    "$ROOT/app/scripts/bundle.sh"
  fi
fi

# ---------------------------------------------------------------- Linux client
if [ "$PLATFORM" = linux ] && [ "$APP_BUILD" = 1 ]; then
  step "Linux client (Rust: altdrive-linux)"
  if ! command -v cargo >/dev/null 2>&1; then
    fail "Rust is missing. Install it from https://rustup.rs/ and run this script again, or run scripts/install.sh --brain to install only the Python brain."
  fi
  PROFILE_DIR=release
  CARGO_FLAGS="--release"
  if [ "${ALTDRIVE_CONFIG:-}" = debug ]; then PROFILE_DIR=debug; CARGO_FLAGS=""; fi
  # shellcheck disable=SC2086
  cargo build --locked $CARGO_FLAGS --manifest-path "$ROOT/clients/Cargo.toml" -p altdrive-linux \
    $( [ "$PIPEWIRE" = 1 ] && echo --features pipewire )
  CLIENT="$ROOT/clients/target/$PROFILE_DIR/altdrive-linux"
  [ -x "$CLIENT" ] || fail "the build finished but $CLIENT is missing"
  echo "    client built at $CLIENT"
  if [ "$PIPEWIRE" = 0 ]; then
    echo "    Wayland capture through PipeWire: re-run with --pipewire (needs libpipewire-0.3-dev and clang)"
  fi
fi

# ---------------------------------------------------------------- done
END=$(date +%s)
step "Ready in $((END - START)) s"
if [ "$PLATFORM" = macos ]; then
  if [ "$APP_BUILD" = 1 ]; then
    echo "    open app/build/AlternativeDrive.app     the app starts its brain by itself"
  fi
  echo "    make doctor                     check permissions and keys, with fixes in plain words"
  echo "    make brain                      run the brain by hand (for the CLI or another client)"
  if [ "$OPEN" = 1 ] && [ "$APP_BUILD" = 1 ]; then
    open "$ROOT/app/build/AlternativeDrive.app"
  fi
else
  echo "    .venv/bin/altdrive run --provider fake:demo --decider local --text \"show me a dry run\""
  echo "    .venv/bin/altdrive doctor       check permissions and keys, with fixes in plain words"
  echo "    .venv/bin/altdrive serve        the brain on ws://127.0.0.1:8765 (terminal 1)"
  if [ "$APP_BUILD" = 1 ]; then
    PROFILE_DIR=release
    [ "${ALTDRIVE_CONFIG:-}" = debug ] && PROFILE_DIR=debug
    echo "    clients/target/$PROFILE_DIR/altdrive-linux --text \"show me a dry run\"     (terminal 2)"
  fi
fi
