# GTK4 preview bootstrap

This path runs **inside the Aspartame development VM, or inside the build
container** started by `scripts/container-build-runtime.sh`. The entry scripts
reject execution anywhere else. They do not
install or configure a host Wayland session.

The ISO profile supplies current Arch GTK4, PyGObject, Wayland, wlroots 0.20,
Meson, GI, and build tools. Casilda itself is the embedded compositor, so
Weston is neither installed nor part of the runtime architecture.

The repository is exposed to the guest through the existing virtio development
share. Because that share is a staged tree rather than a live Git checkout,
always synchronize GTK4 inputs after changing the repository:

```bash
./scripts/sugar-gtk4-dev-sync.sh
```

Then, inside the VM as `aspartame`:

```bash
export GTK4_ROOT=/home/aspartame/Development/gtk4-preview
/mnt/aspartame-dev/gtk4-preview/scripts/sugar-gtk4-init.sh
/mnt/aspartame-dev/gtk4-preview/scripts/sugar-gtk4-build.sh
DISPLAY=:0 XAUTHORITY=/home/aspartame/.Xauthority \
    /mnt/aspartame-dev/gtk4-preview/scripts/sugar-gtk4-run.sh
```

The initializer records every requested ref and resolved SHA in
`$GTK4_ROOT/PINS.tsv`. Build products go under `$GTK4_ROOT/prefix`; mutable
profile, schema, and compositor state goes under `$GTK4_ROOT/runtime`. Neither
path overlaps `/usr`, package-owned `sugar3`, or stable Sugar's profile.

The launcher creates a private D-Bus session and exports the isolated Python,
GI typelib, library, schema, and Sugar data paths. Jarabe creates a normal
GTK4 preview window on the current guest display. Its embedded Casilda widget
owns `$GTK4_ROOT/runtime/wayland-sugar` for Wayland activity clients.

Verify the compositor from another guest shell:

```bash
XDG_RUNTIME_DIR="$GTK4_ROOT/runtime" \
WAYLAND_DISPLAY=wayland-sugar \
wayland-info
```

Home, Journal, Neighborhood, Settings, Help, and shell-mediated Activity launch/stop are verified
with current runtime evidence. The preview is not yet a complete
GTK4 desktop: pointer/keyboard/focus semantic paths are covered, while physical
F1–F6 delivery through the QEMU/X11 frontend remains
open. Use the GTK4 status page and Activity conversion runbook for current
gates.
