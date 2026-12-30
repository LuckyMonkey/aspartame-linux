#!/usr/bin/env bash
# Build the pinned GTK4 runtime in a container and export the archive the ISO
# build needs. No VM and no sudo; needs Docker, about 6 GB of disk and network.
#
#   scripts/container-build-runtime.sh
#   ARCH_SNAPSHOT=2026/12/28 OUT_DIR=/path/to/out scripts/container-build-runtime.sh
#
# Writes to OUT_DIR (default out/): gtk4-preview-standalone.tar.gz,
# runtime-pins.tsv, runtime-packages.txt and container-runtime.log.
set -euo pipefail
project_root=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$project_root/scripts/lib/container.sh"

exec > >(tee "$out/container-runtime.log") 2>&1
echo "source: $(source_revision)"
echo "arch snapshot: ${ARCH_SNAPSHOT:-current mirrors}"
build_image
"$engine" run --rm --init \
    -e ASPARTAME_CONTAINER_BUILD=1 -e HOST_OWNER="$(id -u):$(id -g)" \
    -v "$project_root:/home/aspartame/Projects/aspartame:ro" -v "$out:/out" \
    "$image" /home/aspartame/Projects/aspartame/container/inside-build-runtime.sh
(cd "$out" && sha256sum gtk4-preview-standalone.tar.gz)
