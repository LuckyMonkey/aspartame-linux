#!/usr/bin/env bash
# Boot an ISO in headless, silent QEMU inside a container and record how far it
# gets: serial log, a picture a minute, then the guest's own runtime check,
# lifecycle, Settings, Chirality and per-Activity probes. BOOT_LIMIT covers the
# time to the desktop, not the probes. Without /dev/kvm this is plain emulation and very slow, so
# a pass here is a boot test, not a qualification.
#
#   scripts/container-boot-test.sh out/aspartame-YYYY.MM.DD-x86_64.iso
#   BOOT_LIMIT=5400 RAM=2560 CPUS=2 scripts/container-boot-test.sh ISO
set -euo pipefail
test $# -eq 1 && test -f "$1" || { echo "usage: $0 ISO" >&2; exit 2; }
project_root=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$project_root/scripts/lib/container.sh"
results=$out/boot-test
mkdir -p "$results"
"$engine" build -t aspartame-qemu -f "$project_root/container/Containerfile.qemu" \
    "$project_root/container"
kvm=(); test -w /dev/kvm && kvm=(--device /dev/kvm)
"$engine" run --rm --init "${kvm[@]}" \
    -e BOOT_LIMIT="${BOOT_LIMIT:-3600}" -e RAM="${RAM:-2560}" -e CPUS="${CPUS:-2}" \
    -e HOST_OWNER="$(id -u):$(id -g)" \
    -v "$project_root:/src:ro" -v "$(realpath -- "$1"):/boot.iso:ro" -v "$results:/out" \
    aspartame-qemu /src/container/inside-boot-test.sh 2>&1 | tee "$results/boot.log"
