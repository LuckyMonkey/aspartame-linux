#!/usr/bin/env bash
# Runs inside the build container as root; started by
# scripts/container-build-runtime.sh.
set -euo pipefail

repo=/home/aspartame/Projects/aspartame
source "$repo/scripts/lib/build-environment.sh"
aspartame_in_build_container || {
    echo 'refusing: this is not the Aspartame build container' >&2
    exit 2
}

export GTK4_ROOT=/home/aspartame/Development/gtk4-preview
install -d -o aspartame -g aspartame /home/aspartame/Development

as_user() {
    runuser -u aspartame -- env HOME=/home/aspartame USER=aspartame \
        GTK4_ROOT="$GTK4_ROOT" ASPARTAME_CONTAINER_BUILD=1 "$@"
}

as_user "$repo/scripts/sugar-gtk4-init.sh" "$GTK4_ROOT"
as_user "$repo/scripts/sugar-gtk4-series-check.sh"
as_user "$repo/scripts/sugar-gtk4-build.sh"
as_user bash "$repo/scripts/sugar-gtk4-export.sh" /tmp/gtk4-preview-standalone.tar.gz

owner=${HOST_OWNER:-0:0}
install_out() { install -m 0644 -o "${owner%:*}" -g "${owner#*:}" "$1" "/out/$2"; }
install_out /tmp/gtk4-preview-standalone.tar.gz gtk4-preview-standalone.tar.gz
install_out "$GTK4_ROOT/PINS.tsv" runtime-pins.tsv
{ cat /etc/aspartame-build-container; pacman -Q; } > /tmp/packages.txt
install_out /tmp/packages.txt runtime-packages.txt
