#!/bin/sh
set -eu
: "${TRIM_APPDEST:?}" "${TRIM_PKGVAR:?}"
action=${1:-status}
if [ ! -f "$TRIM_PKGVAR/native-runtime.path" ]; then
  case "$action" in status) exit 3 ;; stop) exit 0 ;; esac
  /bin/sh "$TRIM_APPDEST/native/setup.sh"
fi
runtime=$(cat "$TRIM_PKGVAR/native-runtime.path")
case "$runtime" in "$TRIM_PKGVAR"/runtime-*) ;; *) exit 1 ;; esac
exec "$runtime/node/node" "$TRIM_APPDEST/native/cli.mjs" "$action"
