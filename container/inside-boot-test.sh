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
press() {
    python3 - "$@" <<'PY'
import importlib.util, sys
spec = importlib.util.spec_from_file_location('macro', '/src/scripts/qemu-headless-macro.py')
macro = importlib.util.module_from_spec(spec)
sys.modules['macro'] = macro
spec.loader.exec_module(macro)
qmp = macro.Qmp('/tmp/qmp')
if sys.argv[1] == 'click':
    qmp.click(int(sys.argv[2]), int(sys.argv[3]), 'video0')
else:
    qmp.key(sys.argv[2])
qmp.close()
PY
}
# The image's published live-session root password (customize_airootfs.sh).
guest() {
    timeout "${GUEST_TIMEOUT:-600}" sshpass -p freezer ssh -q -p 2222 -o ConnectTimeout=20 \
        -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null root@127.0.0.1 "$@"
}

[ -w /dev/kvm ] && say 'accelerator: KVM' || say 'accelerator: none (plain emulation)'
"$repo/scripts/run-qemu.sh" > /out/boot-qemu.log 2>&1 &
qemu=$!
ssh_up=0; desktop=0; next=$((SECONDS + 5)); n=0; intro=0; f8_at=0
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
    elif [ "$intro" = 0 ]; then
        # A blank live session opens Sugar's first-run colour page.
        if guest 'pgrep -x metacity >/dev/null'; then
            sleep 40; shot boot-first-run; press click 1855 1040
            intro=1; f8_at=$((SECONDS + 300)); say 'first-run page: clicked Done'
        fi
    elif [ "$SECONDS" -ge "$f8_at" ]; then
        shot boot-before-f8; press key F8
        f8_at=$((SECONDS + 300)); say 'GTK4 Space not up on its own: pressed F8'
    fi
    sleep 10
done
if [ "$ssh_up" = 1 ]; then
    guest 'cat /etc/os-release; cat /usr/lib/aspartame/gtk4-preview/STANDALONE-MANIFEST;
        uname -r; systemctl --failed --no-legend; ps -u aspartame -o pid,args' > /out/boot-guest.txt 2>&1
fi
if [ "$desktop" = 1 ]; then
    # The window maps before the shell has drawn or published its services.
    guest 'pid=$(pgrep -u aspartame -f /sources/sugar/src/jarabe/main.py | head -1)
        bus=$(tr "\0" "\n" < /proc/$pid/environ | sed -n s/^DBUS_SESSION_BUS_ADDRESS=//p)
        for _ in $(seq 120); do
            runuser -u aspartame -- gdbus call --address "$bus" --dest org.freedesktop.DBus \
                --object-path /org/freedesktop/DBus --method org.freedesktop.DBus.ListNames |
                grep -q org.laptop.Journal && exit 0
            sleep 2
        done; exit 1' && say 'GTK4 Journal service: ready' || say 'GTK4 Journal service: not seen'
    sleep 30
    shot boot-desktop
    guest 'cat > /tmp/sugar-gtk4-settings-probe.py' < "$repo/scripts/sugar-gtk4-settings-probe.py"
    guest 'cat > /tmp/matrix.sh' <<'MATRIX'
# One cycle per Activity from the matrix list; unlike the matrix script, go on
# after a failure so a slow machine still yields a count.
s=/usr/lib/aspartame/gtk4-preview/scripts; pass=0; total=0
while IFS='|' read -r bundle pattern; do
    total=$((total + 1))
    if result=$("$s/sugar-gtk4-lifecycle-probe.sh" 1 "$bundle" "$pattern" 2>&1 </dev/null); then
        pass=$((pass + 1)); echo "PASS $bundle"
    else
        echo "FAIL $bundle: $(echo "$result" | tail -1)"
        pkill -u aspartame -f "$pattern"; sleep 2
    fi
done < <(sed -n "s/^    '\(.*|.*\)'$/\1/p" "$s/sugar-gtk4-activity-matrix.sh")
echo "activities passed: $pass of $total"
[ "$pass" = "$total" ]
MATRIX
    scripts=/usr/lib/aspartame/gtk4-preview/scripts
    python=/usr/lib/aspartame/gtk4-preview/venv/bin/python
    while IFS='|' read -r name command; do
        GUEST_TIMEOUT=1800 guest "GTK4_ROOT=/usr/lib/aspartame/gtk4-preview $command" \
            > "/out/boot-check-$name.log" 2>&1 < /dev/null
        say "$name: exit=$? $(tail -1 "/out/boot-check-$name.log")"
        shot "boot-check-$name"
    done <<CHECKS
gtk4-lifecycle|$scripts/sugar-gtk4-lifecycle-probe.sh 3
settings|python3 /tmp/sugar-gtk4-settings-probe.py
chirality-activity|$python $scripts/sugar-gtk4-chirality-activity-roundtrip.py
chirality-object|$python $scripts/sugar-gtk4-chirality-object-roundtrip.py
chirality-crash|$python $scripts/sugar-gtk4-chirality-crash-roundtrip.py
chirality-resume|$python $scripts/sugar-gtk4-chirality-resume-roundtrip.py
activity-matrix|bash /tmp/matrix.sh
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
