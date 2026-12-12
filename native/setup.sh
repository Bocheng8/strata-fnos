#!/bin/sh
set -eu
: "${TRIM_APPDEST:?}" "${TRIM_PKGVAR:?}" "${TRIM_PKGETC:?}"
mkdir -p "$TRIM_PKGVAR" "$TRIM_PKGETC"
expected=$(cat "$TRIM_APPDEST/native-runtime.sha256")
runtime="$TRIM_PKGVAR/runtime-$expected"
if [ ! -f "$runtime/.ready" ]; then
  actual=$(sha256sum "$TRIM_APPDEST/native-runtime.tar.gz" | cut -d' ' -f1)
  if [ "$actual" != "$expected" ]; then
    printf '%s\n' '随包运行时校验失败，请重新下载安装包。' > "${TRIM_TEMP_LOGFILE:-/dev/stderr}"
    exit 1
  fi
  mkdir -p "$runtime"
  tar --no-same-owner -xzf "$TRIM_APPDEST/native-runtime.tar.gz" -C "$runtime"
  touch "$runtime/.ready"
fi
printf '%s\n' "$runtime" > "$TRIM_PKGVAR/native-runtime.path"
exec "$runtime/node/node" "$TRIM_APPDEST/native/cli.mjs" configure
