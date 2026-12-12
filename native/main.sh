#!/bin/sh
set -eu
: "${TRIM_APPDEST:?}" "${TRIM_PKGVAR:?}"
if [ ! -f "$TRIM_PKGVAR/native-runtime.path" ]; then
  /bin/sh "$TRIM_APPDEST/native/setup.sh"
fi
runtime=$(cat "$TRIM_PKGVAR/native-runtime.path")
case "$runtime" in "$TRIM_PKGVAR"/runtime-*) ;; *) exit 1 ;; esac
exec "$runtime/node/node" "$TRIM_APPDEST/native/cli.mjs" "${1:-status}"
