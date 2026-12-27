"""Repository governance, link, CSV tracker, and secret-hygiene validator (SIP-19 / B3)."""

from __future__ import annotations

import csv
import json
import pathlib
import re
import subprocess
import sys

ALLOWED_TASK_STATUSES = {"To Do", "In Progress", "Done"}
REQUIRED_JSON_FILES = ("frontend/package.json", "frontend/tsconfig.json")
TASK_TRACKER_REL = "docs/planning/TASK_TRACKER.csv"
FORBIDDEN_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("OpenAI-style key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("Google AIza key", re.compile(r"\bAIza[0-9A-Za-z_-]{20,}")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[0-9A-Za-z]{20,}")),
    ("Atlassian token", re.compile(r"\bATATT[0-9A-Za-z_-]{20,}")),
    ("Private key header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)
SKIP_SECRET_SCAN_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist"}


def find_broken_markdown_links(root: pathlib.Path) -> list[str]:
    """Return error descriptions for any broken relative links inside repository Markdown files."""
    errors: list[str] = []
    for md in sorted(root.rglob("*.md")):
        if any(part in SKIP_SECRET_SCAN_DIRS for part in md.parts):
            continue
        content = md.read_text(encoding="utf-8")
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", content):
            target = match.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path_part = target.split("#", 1)[0]
            if not path_part:
                continue
            resolved = (md.parent / path_part).resolve()
            if not resolved.exists():
                errors.append(f"{md.relative_to(root)}: broken link -> {target}")
    return errors


def validate_task_tracker(root: pathlib.Path) -> list[str]:
    """Validate 48-row Jira-aligned TASK_TRACKER.csv schema, statuses, and A3->A1->A2 order."""
    csv_path = root / TASK_TRACKER_REL
    if not csv_path.is_file():
        return [f"Missing {TASK_TRACKER_REL}"]

    with csv_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    errors: list[str] = []
    if len(rows) != 48:
        errors.append(f"Expected 48 tasks in {TASK_TRACKER_REL}, found {len(rows)}")

    by_id: dict[str, dict[str, str]] = {}
    for row in rows:
        task_id = row.get("Task ID", "").strip()
        status = row.get("Status", "").strip()
        jira_key = row.get("Jira Key", "").strip()
        if not task_id or not jira_key.startswith("SIP-"):
            errors.append(f"Invalid row identity: Task ID={task_id!r}, Jira Key={jira_key!r}")
        if status not in ALLOWED_TASK_STATUSES:
            errors.append(f"Invalid Jira workflow status for {task_id}: {status!r}")
        by_id[task_id] = row

    if "A3" in by_id and by_id["A3"].get("Dependencies / Gate") != "None":
        errors.append("A3 dependency gate must remain 'None'")
    if "A1" in by_id and by_id["A1"].get("Dependencies / Gate") != "A3":
        errors.append("A1 dependency gate must remain 'A3'")
    if "A2" in by_id and by_id["A2"].get("Dependencies / Gate") != "A1":
        errors.append("A2 dependency gate must remain 'A1'")

    return errors


def _iter_scannable_files(root: pathlib.Path) -> list[pathlib.Path]:
    """Enumerate files eligible for secret scanning (honors .gitignore inside git repos)."""
    if (root / ".git").exists():
        proc = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            files: list[pathlib.Path] = []
            for raw_line in proc.stdout.splitlines():
                rel_path = raw_line.strip()
                if not rel_path:
                    continue
                candidate = root / rel_path
                if any(part in SKIP_SECRET_SCAN_DIRS for part in candidate.parts):
                    continue
                if candidate.is_file():
                    files.append(candidate)
            return sorted(files)

    return [
        item
        for item in sorted(root.rglob("*"))
        if item.is_file() and not any(part in SKIP_SECRET_SCAN_DIRS for part in item.parts)
    ]


def find_secret_hygiene_violations(root: pathlib.Path) -> list[str]:
    """Scan repository files for committed .env files or obvious credential patterns."""
    errors: list[str] = []
    for item in _iter_scannable_files(root):
        rel = item.relative_to(root)
        if rel.name == ".env" or (rel.name.startswith(".env.") and rel.name != ".env.example"):
            errors.append(f"Forbidden env file committed: {rel}")
            continue
        try:
            text = item.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for label, pattern in FORBIDDEN_SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f"Potential secret ({label}) in {rel}")
    return errors


def validate_repository(root: pathlib.Path) -> tuple[bool, list[str]]:
    """Run all governance, JSON config, Markdown link, CSV, and secret checks."""
    errors: list[str] = []

    for rel_json in REQUIRED_JSON_FILES:
        json_path = root / rel_json
        if not json_path.is_file():
            errors.append(f"Missing JSON config: {rel_json}")
            continue
        try:
            json.loads(json_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {rel_json}: {exc}")

    errors.extend(find_broken_markdown_links(root))
    errors.extend(validate_task_tracker(root))
    errors.extend(find_secret_hygiene_violations(root))
    return len(errors) == 0, errors


def main() -> int:
    """CLI entrypoint returning 0 on clean pass and 1 on any governance/hygiene failure."""
    repo_root = pathlib.Path(__file__).resolve().parents[1]
    passed, errors = validate_repository(repo_root)
    if not passed:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(
        "REPO VALIDATION PASSED: JSON configs, Markdown links, TASK_TRACKER.csv, secret scan ok."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
