#!/usr/bin/env bash
# Shared by scripts/container-build-*.sh (host side).
engine=${CONTAINER_ENGINE:-docker}
image=${ASPARTAME_BUILD_IMAGE:-aspartame-build}
out=${OUT_DIR:-$project_root/out}

# Arch rolls, and the classic Space is pinned to the Sugar in
# sugar-overlay/UPSTREAM (0.121-7). This archive date is the last qualified
# image's and still has it. Set ARCH_SNAPSHOT= (empty) for current mirrors.
export ARCH_SNAPSHOT=${ARCH_SNAPSHOT-2026/10/23}

command -v "$engine" >/dev/null || {
    echo "error: $engine is required (set CONTAINER_ENGINE to use another engine)" >&2
    exit 2
}
mkdir -p "$out"
out=$(CDPATH= cd -- "$out" && pwd)

build_image() {
    "$engine" build -t "$image" --build-arg "ARCH_SNAPSHOT=$ARCH_SNAPSHOT" \
        -f "$project_root/container/Containerfile" "$project_root/archiso/aspartame"
}

source_revision() {
    git -C "$project_root" describe --always --dirty --abbrev=40 2>/dev/null || echo unknown
}
