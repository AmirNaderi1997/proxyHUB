#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv-web/bin/python ]; then
  python3 -m venv .venv-web
  .venv-web/bin/python -m pip install --require-hashes -r requirements-web.lock
fi
exec .venv-web/bin/python -m tunnel_app
