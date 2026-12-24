"""Autonomous Security, Provenance, and Code Integrity Audit Scanner (Section 10 Gate).

Author: Lakshitha Dananjaya (devsoniclk)
Co-authored-by: OpenBot <335604065+openbotgit[bot]@users.noreply.github.com>
"""

from __future__ import annotations

import ast
import os
import re
from dataclasses import dataclass, field


@dataclass
class AuditReport:
    passed: bool
    scanned_files: int
    syntax_errors: list[str] = field(default_factory=list)
    secret_findings: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    license_found: bool = False
    author_verified: bool = False

    @property
    def license_ok(self) -> bool:
        return self.license_found

    @property
    def details(self) -> list[str]:
        return self.issues


SECRET_PATTERNS = [
    # Covers PKCS#8, RSA, EC, DSA, OpenSSH and encrypted key headers.
    (
        re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"),
        "Private key block detected",
    ),
    # A name ending in api_key, secret, secret_key or token, optionally quoted (a
    # dict key) or annotated, assigned a long literal. The value class includes
    # _ - . so prefixed tokens (ghp_, sk_live_, xoxb-) and JWTs are caught.
    (
        re.compile(
            r"(?:api[_-]?key|secret(?:[_-]?key)?|token)['\"]?\s*(?::\s*\w+\s*)?[=:]\s*"
            r"['\"][A-Za-z0-9+/=_.\-]{20,}['\"]",
            re.IGNORECASE,
        ),
        "Potential hardcoded token/secret",
    ),
]


SKIPPED_DIRS = frozenset({".git", ".pytest_cache", ".ruff_cache", "__pycache__", ".venv", "venv"})


def audit_repository(target_path: str = ".") -> AuditReport:
    """Performs static syntax verification, license inspection, and secret detection."""
    root_dir = os.path.abspath(target_path)
    # Without this, a mistyped path reports a missing LICENSE, which sends the
    # user looking for the wrong problem.
    if not os.path.isdir(root_dir):
        reason = "does not exist" if not os.path.exists(root_dir) else "is not a directory"
        return AuditReport(
            passed=False,
            scanned_files=0,
            issues=[f"Audit target {target_path!r} {reason}"],
        )
    syntax_errors: list[str] = []
    secret_findings: list[str] = []
    # Anything the audit could not open was not checked, so it fails the gate
    # instead of being skipped silently.
    read_errors: list[str] = []
    issues: list[str] = []
    scanned_count = 0

    license_path = os.path.join(root_dir, "LICENSE")
    license_found = os.path.isfile(license_path)
    author_verified = False

    if license_found:
        try:
            with open(license_path, "r", encoding="utf-8", errors="ignore") as f:
                lic_text = f.read()
        except OSError as e:
            read_errors.append(f"Cannot read file LICENSE: {e}")
        else:
            if "Lakshitha Dananjaya" in lic_text:
                author_verified = True
            else:
                issues.append("LICENSE missing author attribution to Lakshitha Dananjaya")
    else:
        issues.append("LICENSE file not found in root")

    def _walk_error(err: OSError) -> None:
        # os.walk drops a directory it cannot list unless told otherwise.
        rel_dir = os.path.relpath(err.filename, root_dir) if err.filename else root_dir
        read_errors.append(f"Cannot read directory {rel_dir}: {err}")

    for root, dirs, files in os.walk(root_dir, onerror=_walk_error):
        # Prune by directory name below the target, so a target that itself sits
        # under a path such as ~/devenv/ is still scanned.
        dirs[:] = [d for d in dirs if d not in SKIPPED_DIRS]

        for fname in files:
            if not fname.endswith(".py"):
                continue

            fpath = os.path.join(root, fname)
            rel_path = os.path.relpath(fpath, root_dir)
            scanned_count += 1

            try:
                with open(fpath, "rb") as f:
                    source = f.read()
            except OSError as e:
                read_errors.append(f"Cannot read file {rel_path}: {e}")
                continue

            # Parse the raw bytes, as the interpreter does, so a UTF-8 byte order
            # mark or a coding declaration is honoured instead of flagged.
            try:
                ast.parse(source, filename=rel_path)
            except SyntaxError as e:
                syntax_errors.append(f"{rel_path}:{e.lineno} - {e.msg}")

            content = source.decode("utf-8", errors="ignore")

            for pattern, desc in SECRET_PATTERNS:
                if pattern.search(content):
                    secret_findings.append(f"{rel_path}: {desc}")

    issues.extend(read_errors)
    issues.extend(syntax_errors)
    issues.extend(secret_findings)

    passed = (
        (len(read_errors) == 0)
        and (len(syntax_errors) == 0)
        and (len(secret_findings) == 0)
        and license_found
        and author_verified
    )

    return AuditReport(
        passed=passed,
        scanned_files=scanned_count,
        syntax_errors=syntax_errors,
        secret_findings=secret_findings,
        issues=issues,
        license_found=license_found,
        author_verified=author_verified,
    )
