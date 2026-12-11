#!/bin/bash
set -euo pipefail
PUID=${PUID:-1000}
PGID=${PGID:-1000}
[[ "$PUID" =~ ^[1-9][0-9]*$ && "$PGID" =~ ^[1-9][0-9]*$ ]] || { echo 'PUID/PGID must be non-root numeric IDs' >&2; exit 1; }
if ! getent group "$PGID" >/dev/null; then groupadd -g "$PGID" strata; fi
if ! getent passwd "$PUID" >/dev/null; then useradd -u "$PUID" -g "$PGID" -d /data/home -s /bin/bash strata; fi
account=$(getent passwd "$PUID" | cut -d: -f1)
for device in /dev/dri/renderD* /dev/kfd; do
  [ -e "$device" ] || continue
  device_gid=$(stat -c '%g' "$device")
  if ! getent group "$device_gid" >/dev/null; then groupadd -g "$device_gid" "gpu$device_gid"; fi
  device_group=$(getent group "$device_gid" | cut -d: -f1)
  usermod -aG "$device_group" "$account"
done
mkdir -p /data/{home,state,models,workspace,app,runtime} /gateway
mkdir -p /tmp/.X11-unix
chmod 1777 /tmp/.X11-unix
for folder in /data /data/home /data/state /data/models /data/workspace /data/app /data/runtime /gateway; do chown "$PUID:$PGID" "$folder"; done
gosu "$PUID:$PGID" python3 /opt/fnos/bootstrap.py &
loading_pid=$!
trap 'kill "$loading_pid" 2>/dev/null || true' EXIT
python3 /opt/fnos/gpu_dependencies.py
kill "$loading_pid" 2>/dev/null || true
wait "$loading_pid" 2>/dev/null || true
trap - EXIT
if [ ! -f /data/app/Strata.AppImage ]; then
  install -o "$PUID" -g "$PGID" -m 755 /opt/strata/Strata.AppImage /data/app/Strata.AppImage
fi
exec gosu "$PUID:$PGID" /opt/fnos/session.sh
