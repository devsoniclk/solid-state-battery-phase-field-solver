import os

import pytest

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
