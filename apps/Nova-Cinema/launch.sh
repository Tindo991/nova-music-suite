#!/usr/bin/env bash
set -e
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export QT_MEDIA_BACKEND=ffmpeg
export QT_QUICK_CONTROLS_STYLE=Basic
suite="$(cd -- "$here/../.." && pwd)"
exec "$suite/.venv/bin/python" "$here/cinema.py" "$@"
