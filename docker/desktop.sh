#!/bin/bash
set -euo pipefail
if ! python3 -c 'import json,sys;sys.exit(0 if json.load(open("/data/runtime/viewer/permissions.json"))["authorized"] else 1)'; then
  echo "Waiting for fnOS model-folder authorization."
  exec sleep infinity
fi
for n in $(seq 1 60); do xdpyinfo >/dev/null 2>&1 && break; sleep 1; done
cd /data/runtime
wanted=$(sha256sum /data/app/Strata.AppImage | cut -d' ' -f1)
installed=$(cat /data/runtime/app.sha256 2>/dev/null || true)
if [ "$wanted" != "$installed" ] || [ ! -x /data/runtime/squashfs-root/AppRun ]; then
  /data/app/Strata.AppImage --appimage-extract >/data/runtime/logs/extract.log
  printf '%s\n' "$wanted" > /data/runtime/app.sha256
fi
export APPIMAGE=/data/app/Strata.AppImage
export APPDIR=/data/runtime/squashfs-root
python3 /opt/fnos/install_ui.py "$APPDIR"
exec "$APPDIR/AppRun"
