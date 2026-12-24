import builtins
import os

import pytest

from battery_phase_field import audit
from battery_phase_field.audit import audit_repository


def test_audit_self():
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    report = audit_repository(repo_root)
    assert report.scanned_files >= 10
    assert report.license_found is True
    assert report.author_verified is True
    assert len(report.syntax_errors) == 0
    assert len(report.secret_findings) == 0
    assert report.passed is True


def _write_repo(path):
    path.mkdir(parents=True)
    (path / "LICENSE").write_text("MIT License\nCopyright (c) 2026 Lakshitha Dananjaya\n")
    (path / "broken.py").write_text("x = (\n")


def test_audit_scans_a_target_under_a_venv_like_path(tmp_path):
    # The skip list must apply to directory names inside the target, not to any
    # substring of its absolute path ("devenv" contains "venv").
    repo = tmp_path / "devenv" / "repo"
    _write_repo(repo)
    report = audit_repository(str(repo))
    assert report.scanned_files == 1
    assert report.passed is False
    assert any("broken.py" in issue for issue in report.syntax_errors)


def test_audit_scans_subdirectories_whose_names_contain_a_skipped_name(tmp_path):
    repo = tmp_path / "repo"
    _write_repo(repo)
    (repo / "broken.py").unlink()
    nested = repo / "devenv"
    nested.mkdir()
    (nested / "settings.py").write_text("x = (\n")
    skipped = repo / ".venv"
    skipped.mkdir()
    (skipped / "vendored.py").write_text("x = (\n")

    report = audit_repository(str(repo))
    assert report.scanned_files == 1
    assert report.syntax_errors and "settings.py" in report.syntax_errors[0]


@pytest.mark.parametrize("kind", ["", "RSA ", "EC ", "DSA ", "OPENSSH ", "ENCRYPTED "])
def test_audit_flags_private_key_blocks(tmp_path, kind):
    repo = tmp_path / "repo"
    _write_repo(repo)
    (repo / "broken.py").unlink()
    # Built at run time so this test file does not trip the self audit.
    header = "-----BEGIN " + kind + "PRIVATE KEY-----"
    (repo / "deploy.py").write_text(f'KEY = """{header}\nabc\n"""\n')

    report = audit_repository(str(repo))
    assert report.passed is False
    assert report.secret_findings == ["deploy.py: Private key block detected"]


# Values are assembled at run time so this test file does not trip the self audit.
_VALUE = "aB3dE5fG7hJ9kL1mN2pQ4rS6tU8vW0xY2zA4bC6"


@pytest.mark.parametrize(
    "line",
    [
        "token = " + repr(_VALUE),
        "token = " + repr("ghp" + "_" + _VALUE[:36]),
        "api_key = " + repr("sk" + "_live_" + _VALUE[:24]),
        "token = " + repr("xoxb" + "-1234567890-" + _VALUE[:24]),
        "token = " + repr("eyJ" + _VALUE[:12] + "." + _VALUE[12:30] + "." + _VALUE[30:]),
        "SECRET_KEY = " + repr(_VALUE),
        "API_KEY: str = " + repr(_VALUE),
        "settings = {" + repr("api_key") + ": " + repr(_VALUE) + "}",
    ],
)
def test_audit_flags_hardcoded_tokens(tmp_path, line):
    repo = tmp_path / "repo"
    _write_repo(repo)
    (repo / "broken.py").unlink()
    (repo / "settings.py").write_text(line + "\n")

    report = audit_repository(str(repo))
    assert report.passed is False
    assert report.secret_findings == ["settings.py: Potential hardcoded token/secret"]


@pytest.mark.parametrize(
    "line",
    [
        "token = " + repr("short"),
        "tokenizer = " + repr("bert_base_uncased_whole_word"),
        "max_tokens: int = 4096",
    ],
)
def test_audit_ignores_ordinary_assignments(tmp_path, line):
    repo = tmp_path / "repo"
    _write_repo(repo)
    (repo / "broken.py").unlink()
    (repo / "settings.py").write_text(line + "\n")

    report = audit_repository(str(repo))
    assert report.secret_findings == []
    assert report.passed is True


def test_audit_reports_a_missing_target(tmp_path):
    missing = tmp_path / "no_such_repo"
    report = audit_repository(str(missing))
    assert report.passed is False
    assert report.scanned_files == 0
    assert report.issues == [f"Audit target {str(missing)!r} does not exist"]


def test_audit_reports_a_target_that_is_a_file(tmp_path):
    target = tmp_path / "module.py"
    target.write_text("x = 1\n")
    report = audit_repository(str(target))
    assert report.passed is False
    assert report.issues == [f"Audit target {str(target)!r} is not a directory"]


def test_audit_accepts_files_python_itself_accepts(tmp_path):
    # Windows editors often save UTF-8 with a byte order mark, and PEP 263 lets a
    # file declare another encoding. Python runs both, so neither is a syntax error.
    repo = tmp_path / "repo"
    _write_repo(repo)
    (repo / "broken.py").unlink()
    (repo / "bom.py").write_bytes(b"\xef\xbb\xbfx = 1\n")
    (repo / "latin.py").write_bytes(b'# -*- coding: latin-1 -*-\nname = "caf\xe9"\n')

    report = audit_repository(str(repo))
    assert report.scanned_files == 2
    assert report.syntax_errors == []
    assert report.passed is True


def test_audit_flags_bytes_that_do_not_decode_as_utf_8(tmp_path):
    # Without a coding declaration the interpreter rejects this file, so the audit
    # must not hide it by dropping the bad byte.
    repo = tmp_path / "repo"
    _write_repo(repo)
    (repo / "broken.py").unlink()
    (repo / "bad.py").write_bytes(b'name = "caf\xe9"\n')

    report = audit_repository(str(repo))
    assert report.passed is False
    assert report.syntax_errors and report.syntax_errors[0].startswith("bad.py:")


def _deny(path):
    return PermissionError(13, "Permission denied", str(path))


def test_audit_fails_when_a_directory_cannot_be_listed(tmp_path, monkeypatch):
    # An unreadable directory was skipped without a word, so the files in it went
    # unchecked while the audit still passed.
    repo = tmp_path / "repo"
    _write_repo(repo)
    (repo / "broken.py").unlink()
    locked = repo / "locked"
    locked.mkdir()
    (locked / "deploy.py").write_text("x = (\n")

    real_scandir = os.scandir

    def scandir(path="."):
        if os.fspath(path) == str(locked):
            raise _deny(path)
        return real_scandir(path)

    monkeypatch.setattr(os, "scandir", scandir)
    report = audit_repository(str(repo))
    monkeypatch.undo()

    assert report.passed is False
    assert any(issue.startswith("Cannot read directory locked:") for issue in report.issues)


@pytest.mark.parametrize("name", ["deploy.py", "LICENSE"])
def test_audit_fails_when_a_file_cannot_be_read(tmp_path, monkeypatch, name):
    repo = tmp_path / "repo"
    _write_repo(repo)
    (repo / "broken.py").unlink()
    (repo / "deploy.py").write_text("x = 1\n")
    target = str(repo / name)

    def fake_open(path, *args, **kwargs):
        if os.fspath(path) == target:
            raise _deny(path)
        return builtins.open(path, *args, **kwargs)

    monkeypatch.setattr(audit, "open", fake_open, raising=False)
    report = audit_repository(str(repo))

    assert report.passed is False
    assert any(issue.startswith(f"Cannot read file {name}:") for issue in report.issues)
