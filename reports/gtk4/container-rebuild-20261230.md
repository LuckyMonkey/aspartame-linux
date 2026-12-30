# Runtime and ISO rebuilt in containers — 2026-12-30

The October development VM, runtime exports and ISOs were on a drive that is
no longer attached. This rebuild starts from a clean clone at the existing
upstream pins (sugar `beaae56`, sugar-toolkit-gtk4 `9d86a31`) and uses no VM
and no host sudo. Packages come from the Arch archive of 2026-10-23.

| Artifact | Size | sha256 |
| --- | --- | --- |
| `gtk4-preview-standalone.tar.gz` | 33,619,560 bytes | `c0926a6b6762ae566522b537b7c30445d3ca97d4279ddd5c556fbc111f84d069` |
| `aspartame-2026.12.30-x86_64.iso` | 2,141,192,192 bytes | `76dd5af615536a7fb6658b7eb7d5bc541b23ffef0b370daea57ce507ec636782` |

The runtime was built from `1540abfb`, the ISO from `ab19cd79`; nothing the
runtime is made of changed between them. Main packages: Linux 7.2.11, Python
3.14.8, GTK 4.24.1, Sugar 0.121-7, sugar-toolkit-gtk3 0.121-7.1 (the local
rebuild). Checksums differ from October's: the builds are repeatable, not
bit-for-bit.

## Boot test

Headless QEMU, 2 CPUs, 2 GB RAM, **no KVM** (plain emulation), no data disk,
no development share. The only input before the desktop was a click on Done on
the first-run colour page. SSH answered after 138 s, and the GTK4 Space passed
its runtime check after 428 s.

| October check | 2026-10-22/23 | This image, emulated |
| --- | --- | --- |
| `sugar-gtk4-runtime-check.sh gtk4` | ok | ok |
| GTK4 lifecycle probe, 3 cycles | PASS | PASS |
| GTK3 lifecycle probe, 3 cycles | PASS | PASS |
| Settings probe (full) | PASS | PASS |
| Activity matrix, 1 cycle | PASS, 51 | 43 passed, 0 failed, 8 not reached in 30 minutes |
| Chirality activity and crash round-trips | PASS | PASS |
| Chirality object and resume round-trips | PASS | **FAIL**: `initial Journal payload differs` |
| Series check | exact=9 fuzz=0 failed=0 | exact=9 fuzz=0 failed=0 |
| Host suite | 633 passed | 646 passed |
| Full-port receipts (7 candidates) | PASS | not run |
| Two-guest share and join | PASS on the dev build | not run |
| Shell-restart session resume | PASS | not run |
| Reboot with a data disk | PASS (2026-09-19) | not run |

Not reached in the matrix: Paint, Diamond Fusion, Level, Moon, Get Books,
Jukebox, Read, Record. Sound, real graphics and real hardware were not tested.
This is a boot test with partial regression, not a requalification.

![GTK4 Home from the packaged runtime](container-rebuild-gtk4-home-20261230.png)

## Found while rebuilding

- **Wrong toolkit package, silently.** `makepkg` now also writes a `-debug`
  package. `build-sugar-toolkit-package.sh` took the newest file and published
  that one, so the first image carried Arch's stock `sugar-toolkit-gtk3`
  without the key grabber fix. Fixed; the ISO step now refuses such an image.
- **Arch moved to Sugar 0.122.** The classic Space's patches are pinned to
  0.121-7. The ISO step refuses a snapshot with another Sugar.
- **The GTK4 Space gave up on slow machines.** The session waited 10 seconds
  for Metacity and 3 for the datastore; emulation needed about 32 and 12, so
  the first image stayed in the classic Space. With both limits raised, this
  image reached the GTK4 desktop with nothing changed by hand in the guest.
- **Two Chirality probes look out of date.** They expect plain text in the
  saved Write object, but Write has saved RTF since `437d7787`, committed
  after the probes last passed. This comes from reading the code; the probes
  were not changed or rerun.
- **One upstream toolkit test fails** in `sugar-gtk4-check.sh` (54 of 55
  pass): `test_iconentry` expects `__gtype_name__`, which upstream commit
  `c16cc25d` removed.

## Other checks run without a desktop

Static smoke test, activity matrix check, management, Snakepit (including the
expected dependency conflict), Sugar patch sync, modernization, activity
review, activity contract and retirement gate: all pass.

`sugar-gtk4-upstream-status.sh` reports newer upstream heads for sugar,
sugar-toolkit-gtk4, sugar-artwork, sugar-datastore and Casilda.

## Newer pins, trial only

Branch `repin-upstream` moves sugar to `ebbf483` and the toolkit to `a162f18`.
0300 and 0301 rebased without conflicts. Series check exact=9 fuzz=0 failed=0,
runtime build PASS, host suite 646 passed, toolkit unit tests the same 54 of
55. No ISO was built or booted from it, and artwork, datastore and Casilda
were left at their pins.
