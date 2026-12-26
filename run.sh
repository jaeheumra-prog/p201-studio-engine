#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    python3 -c 'import sys; assert (3,11) <= sys.version_info[:2] < (3,15), "Python 3.11-3.14 required"'
    python3 -m venv .venv
fi
if ! .venv/bin/python -c 'import p201, fastapi, opentimelineio, imageio_ffmpeg' 2>/dev/null; then
    .venv/bin/python -m pip install -r requirements.lock
    .venv/bin/python -m pip install --no-deps -e .
fi
exec .venv/bin/python -m p201 "$@"
