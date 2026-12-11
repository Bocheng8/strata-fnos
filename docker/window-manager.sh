#!/bin/bash
set -e
for n in $(seq 1 60); do xdpyinfo >/dev/null 2>&1 && break; sleep 1; done
mkdir -p "$HOME/.config/openbox"
cat > "$HOME/.config/openbox/rc.xml" <<'EOF'
<openbox_config xmlns="http://openbox.org/3.4/rc">
<applications><application class="*"><decor>no</decor><maximized>yes</maximized></application></applications>
<focus><focusNew>yes</focusNew></focus>
<desktops><number>1</number></desktops>
</openbox_config>
EOF
exec openbox --config-file "$HOME/.config/openbox/rc.xml"
