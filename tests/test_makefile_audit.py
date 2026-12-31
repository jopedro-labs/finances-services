"""Tests for Makefile repo-sentinel audit and audit-with-report targets."""

from __future__ import annotations

import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO_ROOT: Path = Path(__file__).resolve().parent.parent


def _make_executable() -> str:
    make_bin: str | None = shutil.which("make")
    assert make_bin is not None, "GNU make must be available in PATH"
    return make_bin


def _write_fake_sentinel(path: Path, write_reports: bool = True) -> Path:
    """Create a local executable fake repo-sentinel CLI for offline testing."""
    script: str = """#!/usr/bin/env python3
import sys
from pathlib import Path

args = sys.argv[1:]
print("FAKE_SENTINEL_ARGS=" + " ".join(args))
if "--output" in args:
    out_json = Path(args[args.index("--output") + 1])
    out_md = Path(args[args.index("--output-md") + 1])
    if WRITE_REPORTS:
        out_json.write_text('{"status": "ok"}\\n', encoding="utf-8")
        out_md.write_text("# Fake Audit Report\\n", encoding="utf-8")
""".replace("WRITE_REPORTS", "True" if write_reports else "False")
    path.write_text(script, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def test_makefile_audit_dry_run_uses_root_reports_and_baseline() -> None:
    """Verify make -n audit audit-with-report targets root reports and sentinel-baseline.toml."""
    res = subprocess.run(  # noqa: S603
        [_make_executable(), "-n", "audit", "audit-with-report"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0
    assert '--baseline "sentinel-baseline.toml"' in res.stdout
    assert '--output "./audit-report.json"' in res.stdout
    assert '--output-md "./audit-report.md"' in res.stdout


@pytest.mark.parametrize("target", ["audit", "audit-with-report"])
@pytest.mark.parametrize("sentinel_val", ["", "/nonexistent/repo-sentinel"])
def test_makefile_audit_missing_binary_fails_closed_exit_2(target: str, sentinel_val: str) -> None:
    """Verify missing or non-executable SENTINEL exits with code 2 (fail-closed)."""
    res = subprocess.run(  # noqa: S603
        [_make_executable(), target, f"SENTINEL={sentinel_val}"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 2
    assert "repo-sentinel binary not found" in res.stderr


def test_makefile_audit_invokes_fake_sentinel_offline(tmp_path: Path) -> None:
    """Verify make audit invokes the resolved SENTINEL binary with expected flags."""
    fake_bin: Path = _write_fake_sentinel(tmp_path / "fake-sentinel")
    res = subprocess.run(  # noqa: S603
        [_make_executable(), "audit", f"SENTINEL={fake_bin}"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0
    assert "FAKE_SENTINEL_ARGS=audit . --mode audit --baseline sentinel-baseline.toml" in res.stdout


def test_makefile_audit_with_report_writes_and_verifies_reports(tmp_path: Path) -> None:
    """Verify make audit-with-report creates non-empty reports and fails closed when missing."""
    fake_ok: Path = _write_fake_sentinel(tmp_path / "fake-sentinel-ok", write_reports=True)
    out_dir: Path = tmp_path / "out"
    out_dir.mkdir()

    res_ok = subprocess.run(  # noqa: S603
        [
            _make_executable(),
            "audit-with-report",
            f"SENTINEL={fake_ok}",
            f"AUDIT_REPORT_DIR={out_dir}",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_ok.returncode == 0
    assert (out_dir / "audit-report.json").read_text(encoding="utf-8").strip()
    assert (out_dir / "audit-report.md").read_text(encoding="utf-8").strip()

    fake_empty: Path = _write_fake_sentinel(tmp_path / "fake-sentinel-empty", write_reports=False)
    empty_dir: Path = tmp_path / "empty_out"
    empty_dir.mkdir()

    res_fail = subprocess.run(  # noqa: S603
        [
            _make_executable(),
            "audit-with-report",
            f"SENTINEL={fake_empty}",
            f"AUDIT_REPORT_DIR={empty_dir}",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res_fail.returncode == 2
    assert "is missing or empty" in res_fail.stderr
