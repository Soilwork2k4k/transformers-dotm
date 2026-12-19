#!/bin/sh
# DOTM RecompLauncher wrapper. --prepare runs setup, --play (or no command) starts the game.
set -eu

DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

if [ "$#" -ge 1 ] && [ "$1" = "--prepare" ]; then
  shift
  PY=""
  if [ -x "$DIR/python/bin/python3" ]; then
    PY="$DIR/python/bin/python3"
  else
    for candidate in python3 python3.13 python3.12 python3.11; do
      if command -v "$candidate" >/dev/null 2>&1; then
        PY="$candidate"
        break
      fi
    done
  fi
  if [ -z "$PY" ]; then
    echo "Python 3.11 or newer is required for setup, but python3 was not found. Install python3 and run Set Up again." >&2
    exit 1
  fi
  if ! "$PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1; then
    echo "Python 3.11 or newer is required for setup. Install a newer python3 and run Set Up again." >&2
    exit 1
  fi
  if ! "$PY" -c 'import tomllib' >/dev/null 2>&1; then
    echo "This Python is missing the tomllib module. Install Python 3.11 or newer and run Set Up again." >&2
    exit 1
  fi
  if [ ! -f "$DIR/tools/builder/recomp_prepare.py" ]; then
    echo "The setup script is missing (tools/builder/recomp_prepare.py). Re-download the release archive." >&2
    exit 1
  fi
  PYTHONUTF8=1
  PYTHONIOENCODING=utf-8
  PYTHONUNBUFFERED=1
  PYTHONDONTWRITEBYTECODE=1
  export PYTHONUTF8 PYTHONIOENCODING PYTHONUNBUFFERED PYTHONDONTWRITEBYTECODE
  unset PYTHONHOME PYTHONPATH PYTHONSTARTUP 2>/dev/null || true
  exec "$PY" -u "$DIR/tools/builder/recomp_prepare.py" "$@"
fi

if [ "$#" -ge 1 ] && [ "$1" = "--play" ]; then
  shift
  DATA=""
  if [ "$#" -ge 1 ]; then
    case "$1" in
      --*) ;;
      *)
        DATA="$1"
        shift
        ;;
    esac
  fi
  if [ -z "$DATA" ]; then
    DATA="${RECOMPLAUNCHER_DATA:-}"
  fi
else
  DATA="${RECOMPLAUNCHER_DATA:-}"
fi
if [ -z "$DATA" ]; then
  DATA="$DIR/recompdata"
fi

case "$DATA" in
  /*) ;;
  *) DATA="$PWD/$DATA" ;;
esac

BIN="$DATA/game/Binaries"
EXE="$BIN/transformers_dotm"
if [ ! -x "$EXE" ]; then
  echo "The game is not installed yet. Run Set Up in RecompLauncher first." >&2
  exit 3
fi
mkdir -p "$DATA/logs" "$DATA/user" "$DATA/cache"
cd "$BIN"
exec "$EXE" "$@" \
  "--app.root=$BIN" \
  "--game_data_root=$DATA/game" \
  "--config_file=$BIN/transformers_dotm.toml" \
  "--user_data_root=$DATA/user" \
  "--cache_root=$DATA/cache" \
  "--app.log_root=$DATA/logs"
