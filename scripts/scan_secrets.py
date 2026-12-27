#!/usr/bin/env python3
"""Reject phones, emails, and common credentials in tracked files."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PATTERNS = (
    ("email", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")),
    ("phone", re.compile(r"(?:\+\d{11,15}|\(\d{2}\)\s*\d{4,5}[\s.-]?\d{4})")),
    ("private-key", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github-token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b|\bghp_[A-Za-z0-9]{20,}\b")),
)


def tracked_files() -> list[Path]:
    skip = {".git", "dist", "__pycache__"}
    files = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in skip for part in path.relative_to(ROOT).parts):
            continue
        files.append(path)
    return files


# The résumé PDFs and the LinkedIn source export hold the contact block.
# Igor approved publishing that phone and email.
CV_CONTACT_OK = {
    "assets/cv/igor-piovezan-linkedin-en.pdf",
    "assets/cv/igor-piovezan-linkedin-pt-br.pdf",
    ".agent-input/igor-piovezan-linkedin-en.pdf",
    ".agent-input/linkedin-profile-en-2026-11-22.txt",
    # Official USJ public approved list (image-only PDF); byte noise matches the email pattern.
    "assets/docs/usj-acafe-2015-1-edital-051-2014-aprovados.pdf",
}
PUBLISHED_EMAIL_FILES = {"content/site.json"}
PUBLISHED_PHONE_FILES = {"content/site.json"}


def published_phone() -> str:
    site = json.loads((ROOT / "content" / "site.json").read_text(encoding="utf-8"))
    return site.get("phone") or ""


def published_email() -> str:
    site = json.loads((ROOT / "content" / "site.json").read_text(encoding="utf-8"))
    return site.get("email") or ""


def main() -> None:
    failures = []
    for path in tracked_files():
        if not path.is_file():
            continue
        if path.suffix.lower() in {".png", ".webp", ".ico"}:
            continue
        if path.relative_to(ROOT).as_posix() in CV_CONTACT_OK:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        allowed = published_email()
        rel = path.relative_to(ROOT).as_posix()
        for label, pattern in PATTERNS:
            if label == "email" and rel in PUBLISHED_EMAIL_FILES and allowed:
                others = [match.group(0) for match in pattern.finditer(text) if match.group(0) != allowed]
                if others:
                    failures.append(f"{rel}: email")
                continue
            if label == "phone" and rel in PUBLISHED_PHONE_FILES and published_phone():
                ok = {published_phone(), (json.loads((ROOT / "content" / "site.json").read_text(encoding="utf-8")).get("phoneHref") or "").replace("tel:", "")}
                others = [m.group(0) for m in pattern.finditer(text) if m.group(0) not in ok]
                if others:
                    failures.append(f"{rel}: phone")
                continue
            match = pattern.search(text)
            if match:
                failures.append(f"{rel}: {label}")
    if failures:
        print("\n".join(failures), file=sys.stderr)
        raise SystemExit(f"{len(failures)} secret or contact hit(s)")
    print("secret scan passed")


if __name__ == "__main__":
    main()
