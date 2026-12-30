#!/usr/bin/env bash
# Build the ISO in a container from a runtime archive made by
# scripts/container-build-runtime.sh. No VM and no sudo, but the container is
# privileged: mkarchiso mounts proc, sys and dev in the image root. Use a
# disposable build machine. Needs about 16 GB of free disk.
#
#   scripts/container-build-iso.sh
#   ARCH_SNAPSHOT=2026/12/28 OUT_DIR=/path/to/out scripts/container-build-iso.sh
#
# Use the same ARCH_SNAPSHOT as for the runtime. Writes the ISO,
# iso-packages.txt and container-iso.log to OUT_DIR (default out/).
set -euo pipefail
project_root=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$project_root/scripts/lib/container.sh"

archive=${GTK4_PREVIEW_ARCHIVE:-$out/gtk4-preview-standalone.tar.gz}
test -f "$archive" || {
    echo "missing runtime archive: $archive; run scripts/container-build-runtime.sh first" >&2
    exit 2
}
archive=$(realpath -- "$archive")

exec > >(tee "$out/container-iso.log") 2>&1
echo "source: $(source_revision)"
echo "arch snapshot: ${ARCH_SNAPSHOT:-current mirrors}"
sha256sum "$archive"
build_image
# An anonymous volume holds the large mkarchiso tree; --rm deletes it.
"$engine" run --rm --init --privileged \
    -e ASPARTAME_CONTAINER_BUILD=1 -e HOST_OWNER="$(id -u):$(id -g)" \
    -v "$project_root:/mnt/aspartame:ro" -v "$out:/out" -v /work \
    -v "$archive:/runtime/gtk4-preview-standalone.tar.gz:ro" \
    "$image" /mnt/aspartame/container/inside-build-iso.sh
(cd "$out" && sha256sum aspartame-*.iso)
