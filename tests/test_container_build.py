"""The no-VM build path keeps the refusals that protect real machines."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUARDED = ("sugar-gtk4-init.sh", "sugar-gtk4-build.sh", "sugar-gtk4-series-check.sh")


@pytest.mark.parametrize("script", GUARDED)
@pytest.mark.parametrize("requested", ("0", "1"))
def test_guarded_scripts_refuse_an_ordinary_machine(script, requested, tmp_path):
    # Asking for container mode is not enough without the image's marker file.
    result = subprocess.run(
        [str(ROOT / "scripts" / script)],
        env={**os.environ, "ASPARTAME_CONTAINER_BUILD": requested,
             "GTK4_ROOT": str(tmp_path / "root")},
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 2
    assert "guest-only" in result.stderr
    assert not (tmp_path / "root").exists()


@pytest.mark.parametrize("script", ("inside-build-runtime.sh", "inside-build-iso.sh"))
def test_container_entry_scripts_check_where_they_run(script):
    text = (ROOT / "container" / script).read_text()
    guard = text.index("aspartame_in_build_container || {")
    assert guard < text.index("pacman" if "iso" in script else "install -d")


def test_toolkit_build_publishes_the_package_not_its_debug_symbols():
    text = (ROOT / "scripts/build-sugar-toolkit-package.sh").read_text()
    pick = next(line for line in text.splitlines() if line.startswith("built="))
    assert "grep -v -- '-debug-'" in pick


def test_only_the_iso_step_is_privileged():
    assert "--privileged" not in (ROOT / "scripts/container-build-runtime.sh").read_text()
    assert "--privileged" in (ROOT / "scripts/container-build-iso.sh").read_text()
