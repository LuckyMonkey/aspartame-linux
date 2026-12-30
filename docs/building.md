# Building

> **Status:** current build entry point · **Goal:** reproducible image +
> inspectable GTK4 preview 🛠️

Build from an Arch Linux environment with `archiso` installed:

```sh
make iso
make test
```

`out/` contains generated images and `work/` contains archiso working data;
neither is committed. This Ubuntu workstation does not currently have
`mkarchiso`, so the repository reports that prerequisite clearly instead of
silently using a non-Arch substitute.

## Build in a container, no VM

From a clean clone, on any x86_64 Linux machine with Docker:

```sh
scripts/container-build-runtime.sh   # -> out/gtk4-preview-standalone.tar.gz
scripts/container-build-iso.sh       # -> out/aspartame-YYYY.MM.DD-x86_64.iso
scripts/container-boot-test.sh out/aspartame-*.iso   # headless QEMU, silent
```

- `container/Containerfile` stands in for the development guest: Arch, the
  profile's packages, the `aspartame` user and its paths.
- The guest-only scripts still refuse ordinary machines. Container mode needs
  `ASPARTAME_CONTAINER_BUILD=1`, the marker file only that image carries, and
  the container engine's own marker (`scripts/lib/build-environment.sh`).
- The ISO step runs a **privileged** container, because `mkarchiso` mounts
  file systems. Use a disposable build machine.
- Packages come from one Arch Linux Archive date (`ARCH_SNAPSHOT`, default
  2026/10/23), so the container and the ISO install the same versions.
  Current Arch has Sugar 0.122, and the classic Space's patches are pinned to
  0.121-7; the ISO step refuses a snapshot whose Sugar differs from
  `sugar-overlay/UPSTREAM`, a runtime made for another Python version, and an
  image without the rebuilt `sugar-toolkit-gtk3`.
- Plan for about 15 GB of free disk. `OUT_DIR` moves the output folder.
- Outputs beside the archives: `runtime-pins.tsv`, `runtime-packages.txt`,
  `iso-packages.txt` and the two build logs.

## Visual build target

![Aspartame Sugar Home](screenshots/home-v0.0.15.png)

A successful development image reaches a real Sugar Home session in QEMU.
## Build contract:

The host build produces a bootable Arch image; the guest preview build applies
and validates the GTK4 overlay against pinned source checkouts. These are
related but distinct artifacts. A passing host test does not prove a guest
surface is mapped, and a screenshot does not prove lifecycle cleanup.

```mermaid
flowchart LR
    A[make test] --> B[make iso]
    B --> C[make run]
    C --> D[sugar-gtk4-build.sh]
    D --> E[QEMU runtime evidence]
```

## Evidence checklist:

- ✅ host tests pass;
- ✅ patch/CSS validation passes in the guest;
- 🔎 runtime logs identify the shell, Space, Activity PID, and Casilda state;
- 🖼️ screenshots are captured at the reference resolution;
- 🧹 stop and abnormal-exit probes leave no orphan process or stale icon.

