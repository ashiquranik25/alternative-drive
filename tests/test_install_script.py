"""The one-line installer (install.sh / install.ps1 served by the website).

Runs the real scripts/install.sh shell script against a tiny fake upstream git
repo: it must clone into the requested folder, run the repo's own
scripts/install.sh, update cleanly on a second run, and fail clearly for a
missing repository. No network, no sudo, nothing outside tmp_path.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "docs" / "install.sh"
PS1 = ROOT / "docs" / "install.ps1"


def find_sh() -> str | None:
    sh = shutil.which("sh")
    if sh:
        return sh
    if os.name == "nt":
        for candidate in (r"C:\Program Files\Git\bin\sh.exe", r"C:\Program Files\Git\usr\bin\sh.exe"):
            if Path(candidate).exists():
                return candidate
    return None


SH = find_sh()
pytestmark = pytest.mark.skipif(SH is None or shutil.which("git") is None, reason="needs sh and git")


def git(repo: Path, *args: str) -> None:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=env)


def make_upstream(tmp_path: Path) -> Path:
    src = tmp_path / "upstream"
    (src / "scripts").mkdir(parents=True)
    (src / "scripts" / "install.sh").write_text(
        '#!/bin/sh\necho "installed from fake repo"\necho ok > installed.txt\n', encoding="utf-8"
    )
    git(src, "init", "-q", "-b", "main")
    git(src, "add", "-A")
    git(src, "commit", "-q", "-m", "first")
    return src


def run_installer(tmp_path: Path, repo: Path, dest: Path) -> subprocess.CompletedProcess:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(tmp_path / "home"),
        "ALTDRIVE_REPO": repo.as_uri(),
        "ALTDRIVE_DIR": str(dest),
    }
    return subprocess.run([SH, str(SCRIPT)], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)


def test_installers_are_present_and_shell_script_is_clean():
    assert SCRIPT.exists() and PS1.exists()
    syntax = subprocess.run([SH, "-n", str(SCRIPT)], capture_output=True, text=True)
    assert syntax.returncode == 0, syntax.stderr


def test_script_runs_only_from_its_last_line():
    lines = [ln for ln in SCRIPT.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    assert "exec sh scripts/install.sh" in lines[-1]


def test_clones_and_runs_the_repo_installer(tmp_path):
    upstream = make_upstream(tmp_path)
    dest = tmp_path / "alternative-drive"
    r = run_installer(tmp_path, upstream, dest)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "installed from fake repo" in r.stdout
    assert (dest / "installed.txt").read_text(encoding="utf-8").strip() == "ok"
    assert (dest / ".git").is_dir()


def test_second_run_updates_an_existing_clone(tmp_path):
    upstream = make_upstream(tmp_path)
    dest = tmp_path / "alternative-drive"
    assert run_installer(tmp_path, upstream, dest).returncode == 0
    (upstream / "scripts" / "install.sh").write_text(
        '#!/bin/sh\necho "installed after update"\necho ok > installed.txt\n', encoding="utf-8"
    )
    git(upstream, "add", "-A")
    git(upstream, "commit", "-q", "-m", "second")
    r = run_installer(tmp_path, upstream, dest)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "installed after update" in r.stdout


def test_missing_repo_fails_and_installs_nothing(tmp_path):
    missing = tmp_path / "does-not-exist"
    dest = tmp_path / "alternative-drive"
    r = run_installer(tmp_path, missing, dest)
    assert r.returncode != 0
    assert "error:" in r.stderr
    assert not (dest / "installed.txt").exists()
