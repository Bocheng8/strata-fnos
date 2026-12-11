#!/bin/bash
set -euo pipefail
umask 077
mkdir -p /data/runtime/{logs,nginx} /data/home/.local/share/strata /data/state/data
python3 /opt/fnos/prepare_session.py
export XDG_RUNTIME_DIR=/data/runtime/xdg
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
export DBUS_SESSION_BUS_ADDRESS="$(dbus-daemon --session --fork --print-address)"
exec supervisord -n -c /data/runtime/supervisord.conf
