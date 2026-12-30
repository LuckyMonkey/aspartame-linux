#!/usr/bin/env bash
# Runs inside the privileged build container as root; started by
# scripts/container-build-iso.sh. Same steps as scripts/build-in-arch-root.sh
# after its chroot is mounted: rebuild sugar-toolkit-gtk3, then mkarchiso.
set -euo pipefail

repo=/mnt/aspartame
source "$repo/scripts/lib/build-environment.sh"
aspartame_in_build_container || {
    echo 'refusing: this is not the Aspartame build container' >&2
    exit 2
}

archive=/runtime/gtk4-preview-standalone.tar.gz
# The runtime holds compiled Python extensions, so the image must ship the
# Python it was built for. Arch rolls: compare before the long build.
pacman -Sy --noconfirm
runtime_python=$(tar -tzf "$archive" |
    sed -n 's#^gtk4-preview/prefix/lib/python\([0-9.]*\)/site-packages/carquinyol/$#\1#p')
image_python=$(LC_ALL=C pacman -Si python |
    awk '/^Version/ && !v {v = $3} END {sub(/^[0-9]+:/, "", v); split(v, p, "."); print p[1] "." p[2]}')
test "$runtime_python" = "$image_python" || {
    echo "runtime was built for Python $runtime_python, the image installs $image_python;" \
        'rebuild the runtime' >&2
    exit 1
}

# profile pacman.conf reads the rebuilt package from this path.
export ASPARTAME_PKG_REPO=/mnt/aspartame-artifacts/repo
mkdir -p "$ASPARTAME_PKG_REPO"
"$repo/scripts/build-sugar-toolkit-package.sh"

PROFILE=$repo/archiso/aspartame OUT_DIR=/work/out WORK_DIR=/work/mkarchiso \
    GTK4_PREVIEW_ARCHIVE=$archive "$repo/scripts/build-iso.sh"

owner=${HOST_OWNER:-0:0}
for iso in /work/out/*.iso; do
    install -m 0644 -o "${owner%:*}" -g "${owner#*:}" "$iso" /out/
done
{ cat /etc/aspartame-build-container
  pacman -Q --root /work/mkarchiso/x86_64/airootfs \
      --dbpath /work/mkarchiso/x86_64/airootfs/var/lib/pacman; } > /tmp/packages.txt
install -m 0644 -o "${owner%:*}" -g "${owner#*:}" /tmp/packages.txt /out/iso-packages.txt
