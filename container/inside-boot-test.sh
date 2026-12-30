#!/usr/bin/env bash
# Runs inside the QEMU container; started by scripts/container-boot-test.sh.
# Boots the ISO with scripts/run-qemu.sh, saves a framebuffer picture every
# minute, and once the desktop answers runs the guest's own checks.
set -uo pipefail
repo=/src
limit=${BOOT_LIMIT:-3600}
start=$SECONDS
export ISO=/boot.iso QEMU_HEADLESS=1 QEMU_SNAPSHOT=1 QEMU_DEV_SHARE_MOUNT=0
export DISK=/tmp/disk.qcow2 DATA_DISK=/tmp/data.qcow2 SERIAL_LOG=/out/boot-serial.log
export QEMU_QMP=/tmp/qmp AUDIO_BACKEND=none

say() { printf '%5ss %s\n' "$((SECONDS - start))" "$*"; }
shot() {
    python3 - "$1" <<'PY'
import json, socket, sys
s = socket.socket(socket.AF_UNIX); s.settimeout(30); s.connect('/tmp/qmp')
f = s.makefile('rw')
f.readline()
for command in ({'execute': 'qmp_capabilities'},
                {'execute': 'screendump', 'arguments': {'filename': '/tmp/shot.ppm'}}):
    f.write(json.dumps(command) + '\n'); f.flush()
    while 'return' not in (reply := json.loads(f.readline())):
        if 'error' in reply:
            raise SystemExit(reply['error']['desc'])
PY
    [ $? -eq 0 ] && magick /tmp/shot.ppm "/out/$1.png"
}
# The image's published live-session root password (customize_airootfs.sh).
guest() {
    timeout "${GUEST_TIMEOUT:-600}" sshpass -p freezer ssh -q -p 2222 -o ConnectTimeout=20 \
        -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null root@127.0.0.1 "$@"
}

[ -w /dev/kvm ] && say 'accelerator: KVM' || say 'accelerator: none (plain emulation)'
"$repo/scripts/run-qemu.sh" > /out/boot-qemu.log 2>&1 &
qemu=$!
ssh_up=0; desktop=0; next=0; n=0
while [ $((SECONDS - start)) -lt "$limit" ] && kill -0 "$qemu" 2>/dev/null; do
    if [ "$SECONDS" -ge "$next" ]; then
        next=$((SECONDS + 60)); n=$((n + 1)); shot "boot-$(printf %03d "$n")" || true
    fi
    if [ "$ssh_up" = 0 ]; then
        GUEST_TIMEOUT=30 guest true && { ssh_up=1; say 'guest: SSH answers'; }
    elif GUEST_TIMEOUT=60 guest "runuser -u aspartame -- env GTK4_ROOT=/usr/lib/aspartame/gtk4-preview \
            /usr/lib/aspartame/gtk4-preview/scripts/sugar-gtk4-runtime-check.sh gtk4" \
            > /tmp/check 2>&1; then
        desktop=1; say "$(tail -1 /tmp/check)"; break
    fi
    sleep 10
done
if [ "$ssh_up" = 1 ]; then
    guest 'cat /etc/os-release; cat /usr/lib/aspartame/gtk4-preview/STANDALONE-MANIFEST;
        uname -r; systemctl --failed --no-legend; ps -u aspartame -o pid,args' > /out/boot-guest.txt 2>&1
fi
if [ "$desktop" = 1 ]; then
    shot boot-desktop
    scripts=/usr/lib/aspartame/gtk4-preview/scripts
    while IFS='|' read -r name command; do
        GUEST_TIMEOUT=1200 guest "GTK4_ROOT=/usr/lib/aspartame/gtk4-preview $command" \
            > "/out/boot-check-$name.log" 2>&1 < /dev/null
        say "$name: exit=$? $(tail -1 "/out/boot-check-$name.log")"
        shot "boot-check-$name"
    done <<CHECKS
gtk4-lifecycle|$scripts/sugar-gtk4-lifecycle-probe.sh 3
gtk3-lifecycle|$scripts/sugar-gtk3-lifecycle-probe.sh 3
CHECKS
else
    [ "$ssh_up" = 1 ] && say "desktop check not passed: $(tail -1 /tmp/check)"
    shot boot-last
    say "stopped after the ${limit}s limit or a QEMU exit"
fi
kill "$qemu" 2>/dev/null; pkill qemu-system
chown -R "${HOST_OWNER:-0:0}" /out
[ "$desktop" = 1 ]
