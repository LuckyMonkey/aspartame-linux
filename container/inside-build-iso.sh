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

# mkarchiso keeps everything until it exits. Small build disks need the room,
# so free what is finished with before the next large file: the downloads
# (about 2 GB) before compressing the root, the unpacked root (about 4.5 GB)
# before writing the ISO.
cat > /usr/local/bin/mksquashfs <<'EOF'
#!/bin/sh
rm -rf /var/cache/pacman/pkg/*
exec /usr/bin/mksquashfs "$@"
EOF
cat > /usr/local/bin/xorriso <<'EOF'
#!/bin/sh
work=/work/mkarchiso
if [ -s "$work/iso/arch/x86_64/airootfs.sfs" ] && ! grep -q " $work/x86_64/" /proc/mounts; then
    rm -rf "$work/x86_64/airootfs"
fi
exec /usr/bin/xorriso "$@"
EOF
chmod 0755 /usr/local/bin/mksquashfs /usr/local/bin/xorriso
export PATH="/usr/local/bin:$PATH"

PROFILE=$repo/archiso/aspartame OUT_DIR=/out WORK_DIR=/work/mkarchiso \
    GTK4_PREVIEW_ARCHIVE=$archive "$repo/scripts/build-iso.sh"

owner=${HOST_OWNER:-0:0}
chown "$owner" /out/aspartame-*.iso
{ cat /etc/aspartame-build-container; cat /work/mkarchiso/iso/arch/pkglist.x86_64.txt; } \
    > /tmp/packages.txt
install -m 0644 -o "${owner%:*}" -g "${owner#*:}" /tmp/packages.txt /out/iso-packages.txt
