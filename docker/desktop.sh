#!/bin/bash
set -euo pipefail
if [ "${STRATA_REQUIRE_AUTHORIZATION:-0}" = 1 ] && [ "${STRATA_MODEL_AUTHORIZED:-0}" != 1 ]; then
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
