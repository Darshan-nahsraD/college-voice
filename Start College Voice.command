#!/bin/zsh
cd "$(dirname "$0")" || exit 1
exec .venv/bin/python -u app.py -t webrtc --port 7861
