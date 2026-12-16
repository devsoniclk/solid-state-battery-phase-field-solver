import os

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
