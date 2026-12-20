#!/usr/bin/env python3
"""Offline guard for Rosetta source digests, adapted from Civic Blueprint's
source-digest-kit/scripts/check-anchors.py. Checks structure, not truth.
"""

import argparse
import os
import re
import sys
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2]
FOUNDATIONS = {
    name: DOCS / "foundations" / name for name in ("PRINCIPLES.md", "CONTEXT.md")
}
FIELDS = (
    "source_type", "source_ref", "coverage", "scope", "limitations",
    "prior_mediation", "visibility", "provenance",
)
ENUMS = {
    "source_type": ("book", "conversation", "other"),
    "coverage": ("complete", "selective", "indirect", "unavailable"),
    "visibility": ("private", "public"),
}
SECTIONS = ("Claims", "Mapping", "Verification")
LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
PLACE_RE = re.compile(
    r"^(?:tk|xxx|n/a|null|none here)$|\b(?:todo|tbd|fixme|placeholder|changeme)\b"
    r"|^\s*(?:\[[^\]]+\]|<[^>]+>)\s*$", re.IGNORECASE
)
BLOCKS = {"|", ">", "|-", ">-", "|+", ">+"}


def headings(path: Path) -> list[tuple[str, str, str]]:
    counts, rows = {}, []
    for line in plain_text(path.read_text(encoding="utf-8-sig")).splitlines():
        match = HEADING_RE.match(line)
        if match is None:
            continue
        title = match.group(2).strip()
        base = re.sub(r"[^\w\s-]", "", title.strip().lower(), flags=re.UNICODE).replace(" ", "-")
        seen = counts.get(base, 0)
        counts[base] = seen + 1
        rows.append((match.group(1), title, base if seen == 0 else f"{base}-{seen}"))
    return rows


def plain_text(text: str) -> str:
    kept, marker = [], None
    for line in text.splitlines():
        match = FENCE_RE.match(line)
        if marker is not None:
            if line.strip().startswith(marker) and not line.strip().strip(marker[0]):
                marker = None
        elif match is not None:
            marker = match.group(1)
        else:
            kept.append(line)
    return "\n".join(kept)


def shown(path: Path) -> str:
    try:
        return path.resolve().relative_to(DOCS.resolve()).as_posix()
    except ValueError:
        return path.name


def front_matter(text: str, name: str) -> tuple[dict[str, str], str, list[str]] | list[str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return [f"{name}: missing opening --- front matter"]
    end = next((i for i, line in enumerate(lines) if i and line.strip() == "---"), 0)
    if end == 0:
        return [f"{name}: front matter is missing the closing ---"]
    fields, seen, errors = {}, set(), []
    for line in lines[1:end]:
        if not line.strip() or line.startswith("#"):
            continue
        key, sep, raw = (part.strip() for part in line.partition(":"))
        if line[0].isspace() or sep != ":" or re.fullmatch(r"[A-Za-z_]\w*", key) is None:
            errors.append(f"{name}: front matter has a line that is not a bare field")
            continue
        if key not in FIELDS:
            errors.append(f"{name}: unknown front matter field")
            continue
        if key in seen:
            errors.append(f"{name}: duplicate front matter field {key}")
            continue
        seen.add(key)
        if raw in BLOCKS:
            raw = ""
        elif len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
            raw = raw[1:-1].strip()
        if not raw:
            errors.append(f"{name}: {key} must be a nonempty single line")
        elif PLACE_RE.search(raw) or re.search(r"\w", raw) is None:
            errors.append(f"{name}: {key} looks like a placeholder")
        elif key in ENUMS and raw not in ENUMS[key]:
            errors.append(f"{name}: {key} must be {', '.join(ENUMS[key])}")
        else:
            fields[key] = raw
    for key in FIELDS:
        if key not in seen:
            errors.append(f"{name}: missing front matter field {key}")
    return fields, plain_text("\n".join(lines[end + 1 :])), errors


def check_file(path: Path) -> list[str]:
    """Check one reading without opening its underlying source."""
    name = shown(path)
    try:
        parsed = front_matter(path.read_text(encoding="utf-8-sig"), name)
    except (OSError, UnicodeDecodeError):
        return [f"{name}: could not read digest as UTF-8 text"]
    if isinstance(parsed, list):
        return parsed
    fields, plain, errors = parsed
    found = set(re.findall(r"^## (.+?)\s*$", plain, re.MULTILINE))
    for title in SECTIONS:
        if title not in found:
            errors.append(f"{name}: missing heading ## {title}")
    private = fields.get("visibility") == "private"
    if fields.get("source_type") == "conversation":
        if not private:
            errors.append(f"{name}: conversation digests must set visibility to private")
        evidence = re.findall(r"^Evidence:(.*)$", plain, re.MULTILINE)
        if not evidence or any(
            len(row.split("|")) != 3 or not all(part.strip() for part in row.split("|"))
            for row in evidence
        ):
            errors.append(f"{name}: expected Evidence: locator | speaker | stance")
    if private and any((item / ".git").exists() for item in path.resolve().parents):
        errors.append(f"{name}: private digests must not be stored in a Git checkout")
    return errors + check_links(path, name, plain, private)


def check_links(path: Path, name: str, plain: str, private: bool) -> list[str]:
    """Validate both the live heading and the actual file behind each mapping."""
    errors = []
    live: dict[str, dict[str, str]] = {}
    for base, target in FOUNDATIONS.items():
        try:
            live[base] = {frag: title for _, title, frag in headings(target)}
        except (OSError, UnicodeDecodeError):
            errors.append(f"{name}: foundations/{base} could not be read")
    hit, root = {base: False for base in live}, path.resolve().parent
    for match in LINK_RE.finditer(plain):
        href_path, _, frag = match.group(2).strip().partition("#")
        href_path, frag = href_path.split(" ", 1)[0], frag.split(" ", 1)[0]
        base = Path(href_path).name
        if base not in live:
            continue
        where, pure = f"{name}: foundation link targeting {base}", Path(href_path)
        if pure.is_absolute() and not private:
            errors.append(f"{where} uses an absolute path, which requires visibility private")
        if (root / pure).resolve() != FOUNDATIONS[base].resolve():
            errors.append(f"{where} does not resolve to foundations/{base}")
            continue
        title = live[base].get(frag)
        if not frag:
            errors.append(f"{where} is missing an anchor")
        elif title is None:
            errors.append(f"{where} has an anchor that is not a live heading")
        elif match.group(1) != title:
            errors.append(f'{where} must use the live heading "{title}" as its label')
        elif not pure.is_absolute() or private:
            hit[base] = True
    for base, ok in hit.items():
        if not ok:
            errors.append(f"{name}: missing a verbatim link to foundations/{base}")
    return errors


def digest_files(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(target, followlinks=False):
        dirnames[:] = [name for name in dirnames if not name.startswith(".")]
        for name in filenames:
            path = Path(dirpath) / name
            if name.endswith("-digest.md") and not name.startswith(".") and not path.is_symlink():
                found.append(path)
    return sorted(found)


def list_headings() -> tuple[int, str]:
    blocks, problems = [], []
    for base, target in FOUNDATIONS.items():
        rel = f"foundations/{base}"
        try:
            rows = headings(target)
        except (OSError, UnicodeDecodeError):
            problems.append(f"error: {rel} could not be read")
            continue
        if rows:
            body = "\n".join(f"  {marks} {title}\n    #{frag}" for marks, title, frag in rows)
            blocks.append(f"# {rel}\n{body}")
        else:
            problems.append(f"error: {rel} has no headings")
    return (1 if problems else 0), "\n".join(problems or blocks) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="check_digest.py", description=__doc__)
    parser.add_argument("path", nargs="?")
    parser.add_argument("--list-headings", action="store_true")
    args = parser.parse_args(argv)
    if args.list_headings:
        code, text = list_headings()
        print(text, end="", file=sys.stdout if code == 0 else sys.stderr)
        return code
    target = Path(args.path) if args.path else None
    if target is None or not target.exists():
        detail = "provide a digest file or directory, or pass --list-headings" if target is None else f"{shown(target)} does not exist"
        print(f"error: {detail}", file=sys.stderr)
        return 1
    files = digest_files(target)
    errors = [err for path in files for err in check_file(path)]
    if not files or errors:
        text = "error: no *-digest.md files found" if not files else "AUTHORING GUARD FAILED\n" + "\n".join(f"  - {err}" for err in errors)
        print(text, file=sys.stderr)
        return 1
    noun = "digest" if len(files) == 1 else "digests"
    print(f"OK: {len(files)} {noun}; front matter, sections, and foundation links match.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
