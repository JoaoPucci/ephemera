"""Invocation tests for scripts/release.sh's pre-flight checks.

A stub `git` on PATH stands in for the real one, so nothing here touches a
repository or a remote. The stub reports a dirty working tree, which makes
the script stop at the check right after the tag lookups: seeing that
message means the remote-tag check let the release through.
"""

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "release.sh"
PASSED_TAG_CHECK = "Working tree has uncommitted changes"

RunRelease = Callable[[str], subprocess.CompletedProcess[str]]

GIT_STUB = """#!/usr/bin/env bash
case "$1 $2" in
  "rev-parse --verify") exit 1 ;;
  "rev-parse --abbrev-ref") echo main ;;
  "ls-remote --tags") {ls_remote} ;;
  "diff-index --quiet") exit 1 ;;
  *) echo "unexpected git call: $*" >&2; exit 99 ;;
esac
"""


@pytest.fixture
def run_release(tmp_path: Path) -> RunRelease:
    def _run(ls_remote: str) -> subprocess.CompletedProcess[str]:
        stub = tmp_path / "git"
        stub.write_text(GIT_STUB.format(ls_remote=ls_remote))
        stub.chmod(0o755)
        env = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
        return subprocess.run(
            ["bash", str(SCRIPT), "v1.2.3"],
            env=env,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )

    return _run


def test_existing_remote_tag_is_detected_when_more_output_follows(
    run_release: RunRelease,
) -> None:
    # Enough output after the match to overflow the pipe buffer, so git is
    # still writing when a reader that stops at the first match goes away.
    result = run_release(
        "echo 'abc refs/tags/v1.2.3'; seq -f 'abc refs/tags/v9.9.%.0f' 200000"
    )
    assert "already exists on origin" in result.stderr
    assert result.returncode == 1


def test_remote_lookup_failure_aborts_the_release(run_release: RunRelease) -> None:
    result = run_release("echo 'fatal: unable to access remote' >&2; exit 128")
    assert result.returncode != 0
    assert PASSED_TAG_CHECK not in result.stderr


def test_peeled_remote_tag_is_detected(run_release: RunRelease) -> None:
    result = run_release("echo 'abc refs/tags/v1.2.3^{}'")
    assert "already exists on origin" in result.stderr


@pytest.mark.parametrize("remote", ["true", "echo 'abc refs/tags/v1.2.30'"])
def test_absent_remote_tag_passes_the_check(
    run_release: RunRelease, remote: str
) -> None:
    result = run_release(remote)
    assert PASSED_TAG_CHECK in result.stderr
