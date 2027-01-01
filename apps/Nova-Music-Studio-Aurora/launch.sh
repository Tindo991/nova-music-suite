#!/usr/bin/env bash
set -e
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
suite="$(cd -- "$here/../.." && pwd)"
exec "$suite/.venv/bin/python" "$here/aurora.py" "$@"
