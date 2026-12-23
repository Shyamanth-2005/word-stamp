#!/bin/sh
cd "$(dirname "$0")" || exit 1
exec .venv/bin/python -X utf8 server.py
