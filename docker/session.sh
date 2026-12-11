#!/bin/bash
set -euo pipefail
umask 077
mkdir -p /data/runtime/{logs,nginx} /data/home/.local/share/strata /data/state/data
python3 /opt/fnos/prepare_session.py
export XDG_RUNTIME_DIR=/data/runtime/xdg
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
exec dbus-run-session -- supervisord -n -c /data/runtime/supervisord.conf
