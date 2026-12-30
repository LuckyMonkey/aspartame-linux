#!/usr/bin/env bash
# Shared by scripts/container-build-*.sh (host side).
engine=${CONTAINER_ENGINE:-docker}
image=${ASPARTAME_BUILD_IMAGE:-aspartame-build}
out=${OUT_DIR:-$project_root/out}

command -v "$engine" >/dev/null || {
    echo "error: $engine is required (set CONTAINER_ENGINE to use another engine)" >&2
    exit 2
}
mkdir -p "$out"
out=$(CDPATH= cd -- "$out" && pwd)

build_image() {
    "$engine" build -t "$image" --build-arg "ARCH_SNAPSHOT=${ARCH_SNAPSHOT:-}" \
        -f "$project_root/container/Containerfile" "$project_root/archiso/aspartame"
}

source_revision() {
    git -C "$project_root" describe --always --dirty --abbrev=40 2>/dev/null || echo unknown
}
