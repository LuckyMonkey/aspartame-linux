# Aspartame handoff — 2026-12-30

This file holds the current state only. Earlier checkpoints are in git
history.

## State
- **Upstream pins:** sugar PR #1106 `beaae56`; sugar-toolkit-gtk4 main
  `9d86a31`.
  - Aspartame's changes are `0300` (sugar) and `0301` (toolkit), plus
    seven datastore/ext/Log/Casilda patches.
  - Older patches are kept in `patches/gtk4-preview/folded/` for history
    and intent tests.
  - Procedure: `docs/sugar-modernization/UPSTREAM_SYNC.md`.
- **October artifacts are gone.** The development VM, the runtime exports
  (`ccce1187…`) and the October ISOs (`c0d0a5fc…` and earlier) were only on
  one build volume, under `aspartame-build/`. That drive is no longer
  attached, and no other copy is known. The October reports still describe
  them; nothing in this repository needs them.
- **Rebuilt from source, no VM:** on 2026-12-30, at the same pins and an October
  package set. ISO `aspartame-2026.12.30-x86_64.iso` (sha256 `76dd5af6…`),
  runtime export `c0926a6b…`. It boots to the GTK4 Home in emulation. The full
  October qualification has **not** been repeated on it.
  Evidence and limits: `reports/gtk4/container-rebuild-20261230.md`.
- **Conversion tracker:** every gate is closed, including two-guest share
  and join.
- **Default Space:** GTK4. GTK3 keeps running as the F7 recovery Space
  (`ASPARTAME_DEFAULT_SPACE=gtk3` restores the old default).
- **Retirement gate:** PASS (`scripts/sugar-gtk4-retirement-gate.sh`).
  - All seven candidates are FULL PORT: Markdown, Pippy, Abacus, Finance,
    Jukebox, Write, Portfolio. Gaps are listed per Activity in
    `docs/sugar-modernization/ACTIVITY_PORT_CLASSIFICATION.md`.
  - Color My World left the list (no GTK3 version).
  - Nothing is removed. GTK3 packages stay until a separate decision.
- **Host suite:** `tests/Containerfile` runs it anywhere (646 passed on 2026-12-30).

## Building the ISO
Without a VM, from a clean clone (details: `docs/building.md`):

    scripts/container-build-runtime.sh
    scripts/container-build-iso.sh
    scripts/container-boot-test.sh out/aspartame-*.iso

- Needs Docker and about 15 GB of free disk. The ISO step uses a privileged
  container, so run it on a disposable machine.
- Packages come from the Arch archive of 2026-10-23. Current Arch ships Sugar
  0.122; the classic Space's patches are pinned to 0.121-7.
- Keep copies of `out/` in two places. Losing the only copy is what made this
  path necessary.

The older path still works where an Arch build root and a guest exist: export
with `scripts/sugar-gtk4-export.sh`, copy the archive to
`aspartame-build/artifacts/gtk4-preview-standalone.tar.gz`, run `make iso`.

## Next
- Requalify the rebuilt ISO on a machine with KVM: the rows marked "not run"
  in the report above, and the last 8 Activities of the matrix.
- Update the Chirality object and resume probes: they expect plain text from
  Write, which saves RTF since `437d7787`.
- Branch `repin-upstream` moves to sugar `ebbf483` and toolkit `a162f18`. Its
  runtime builds; no ISO was made or booted from it.
0. **Move the classic Space to Sugar 0.122.** Arch has 0.122-3 and
   sugar-toolkit-gtk3 0.122-1. Until the overlay, the key grabber patch and
   `sugar-overlay/UPSTREAM` move, images must use an October package set and
   get no newer security fixes.
1. **GTK3 removal (owner decision).** The evidence gate passes. Next would
   be a disposable image without the GTK3 packages, qualified with the
   same receipts and regression, before touching the main image. Keep
   the F7 recovery Space until then.
2. **Open proposals:** see `docs/OPEN-PROPOSALS.md`.
   - Unknown-key preservation for JSON payloads.
   - Snakepit GUI workflow observability.
   - Activity Manager semantics.
   - Chirality handoff and resume validation.
3. **Collaboration:** test joining from the Neighborhood view and
   exchanging content between peers.
4. **Upstream:** report the bugs listed on issue #1 to Sugar Labs.

## Guest workflow notes
- Boot a test VM with `QEMU_HEADLESS=1 QEMU_SNAPSHOT=1` and add
  `QEMU_DEV_SHARE_MOUNT=0` for packaged runs. SSH is on port 2222; QMP is
  `/tmp/aspartame-qemu-qmp`.
- `./scripts/ssh-asp` needs `SSH_ASKPASS=/tmp/aspartame-askpass
  SSH_ASKPASS_REQUIRE=force`; do not use BatchMode.
- Receipts: copy `scripts/sugar-gtk4-fullport-probe.py` to `/tmp` in the
  guest, then run `scripts/sugar-gtk4-fullport-receipt.py <candidate>`
  on the host. The guest probes in `/usr/lib/aspartame/gtk4-preview/scripts`
  need `GTK4_ROOT=/usr/lib/aspartame/gtk4-preview`; the lifecycle probes
  and the matrix run as root.
- On the ISO, the packaged runtime is `/usr/lib/aspartame/gtk4-preview`,
  and its probes are in `scripts/` there. Copy
  `sugar-gtk4-settings-probe.py` to `/tmp` first.
