#!/usr/bin/env bash
# Where the GTK4 preview may be built.
#
# These scripts write under /home/aspartame and compile a private GTK4 stack,
# so they refuse ordinary machines. Two places are accepted:
#   1. an Aspartame system (IMAGE_ID=aspartame in /etc/os-release);
#   2. the build container from container/Containerfile, in container mode.
# Container mode needs all three of: the explicit ASPARTAME_CONTAINER_BUILD=1
# request, the marker file only that image carries, and a container engine's
# own marker. Setting the variable on a real machine changes nothing.

aspartame_in_guest() {
    grep -qx 'IMAGE_ID=aspartame' /etc/os-release 2>/dev/null
}

aspartame_in_build_container() {
    [ "${ASPARTAME_CONTAINER_BUILD:-0}" = 1 ] &&
        [ -f /etc/aspartame-build-container ] &&
        { [ -e /.dockerenv ] || [ -e /run/.containerenv ]; }
}

aspartame_require_build_environment() {
    aspartame_in_guest && return 0
    aspartame_in_build_container && return 0
    echo "$1" >&2
    echo 'Without a VM, use scripts/container-build-runtime.sh.' >&2
    return 2
}
