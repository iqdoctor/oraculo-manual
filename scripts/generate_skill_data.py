#!/usr/bin/env python3
"""Generate the searchable Oráculo Manual skill from verified EPUB records."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.extract_validate import (  # noqa: E402
    EPUB_SHA256,
    EPUB_URL,
    compare,
    parse_epub,
    sha256,
    validate_numbering,
)

SKILL = ROOT / "skills" / "oraculo-manual"
SKILL_ENTRYPOINT = "SKILL.md"
MAXIMS_FILE = "maxims.txt"
CONTEXT_CUES = json.loads((ROOT / "scripts" / "context-cues.json").read_text(encoding="utf-8"))
ALLOWED_CUES = {
    "Social relations and community", "Handling conflict and opposition",
    "Effective action and execution", "Reputation and public standing",
    "Judgment, learning, and discernment", "Speech, silence, and communication",
    "Timing and opportunity", "Prudence and careful action",
    "Self-command and personal conduct", "Fortune, success, and adversity",
    "Appearance and public perception", "Power, office, and courtly life",
    "Character, conduct, and values", "Practical judgment in everyday affairs",
}

TOPICS_START = "  # BEGIN GENERATED TOPICS"
TOPICS_END = "  # END GENERATED TOPICS"
INDEX_START = "<!-- BEGIN GENERATED MAXIM INDEX -->"
INDEX_END = "<!-- END GENERATED MAXIM INDEX -->"


def validate_context_cues() -> None:
    if set(CONTEXT_CUES) != {str(number) for number in range(1, 301)}:
        raise ValueError("Context cue map must cover exactly maxim numbers 1..300")
    if not set(CONTEXT_CUES.values()) <= ALLOWED_CUES:
        raise ValueError("Context cue map contains an unsupported label")


def cue(entry: dict) -> str:
    return CONTEXT_CUES[str(entry["number"])]


def replace_marked_block(template: str, start: str, end: str, replacement: str) -> str:
    """Replace generated content while preserving all manually maintained text."""
    if template.count(start) != 1 or template.count(end) != 1:
        raise ValueError(f"SKILL.md must contain exactly one {start!r} and {end!r} marker")
    before, remainder = template.split(start, 1)
    _, after = remainder.split(end, 1)
    if template.index(start) >= template.index(end):
        raise ValueError(f"SKILL.md markers are out of order: {start!r} before {end!r}")
    return f"{before}{start}\n{replacement}\n{end}{after}"


def _topic_block(entries: list[dict]) -> str:
    by_topic: dict[str, list[int]] = defaultdict(list)
    for entry in entries:
        by_topic[cue(entry)].append(entry["number"])
    return "\n".join(
        ["  topics: |", *(
            f"    {topic}: {', '.join(map(str, numbers))}"
            for topic, numbers in by_topic.items()
        )]
    )


def _index_block(entries: list[dict]) -> str:
    return "\n".join(
        ["## Maxim Index", ""]
        + [f'{entry["number"]}. {entry["heading"]}' for entry in entries]
    )


def _record_data(entries: list[dict]) -> str:
    records: list[str] = []
    for entry in entries:
        heading = entry["heading"]
        body = entry["body"]
        if not heading or not body or any(ch in heading + body for ch in "\r\n"):
            raise ValueError(f"Maxim {entry['number']} is not a complete two-line record")
        records.append(f'{entry["number"]}. {heading}\n{body}')
    return "\n\n".join(records) + "\n"


def _stage_output(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        mode = (path.stat().st_mode & 0o777) if path.exists() else 0o644
        os.chmod(temporary, mode)
        return temporary
    except Exception:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise


def _restore_output(path: Path, previous: tuple[bytes, int] | None) -> None:
    if previous is None:
        path.unlink(missing_ok=True)
        return
    content, mode = previous
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def generate(epub: Path, pdf: Path | None = None) -> None:
    """Verify sources and all rendered content before touching product outputs."""
    validate_context_cues()
    if pdf is None:
        raise ValueError("PDF input is required: validate PDF/EPUB equality before generation")
    if sha256(epub) != EPUB_SHA256:
        raise ValueError("Pinned EPUB SHA-256 mismatch")

    with tempfile.TemporaryDirectory(prefix="oraculo-compare-") as temp:
        report = compare(pdf, epub, Path(temp) / "report.json")
        if report["matches"] != 300 or not report["normalized_streams_equal"]:
            raise ValueError("PDF/EPUB comparator did not pass all 300 records")

    entries = parse_epub(epub)
    validate_numbering(entries, "EPUB")
    if len(entries) != 300 or any(not entry.get("heading") or not entry.get("body") for entry in entries):
        raise ValueError("EPUB must provide complete headings and bodies for all 300 maxims")

    skill_path = SKILL / SKILL_ENTRYPOINT
    skill_template = skill_path.read_text(encoding="utf-8")
    skill_content = replace_marked_block(skill_template, TOPICS_START, TOPICS_END, _topic_block(entries))
    skill_content = replace_marked_block(skill_content, INDEX_START, INDEX_END, _index_block(entries))
    maxims_content = _record_data(entries)

    # Prepare the coupled outputs before promoting either one. If promotion
    # fails, restore every path already replaced to its previous state.
    SKILL.mkdir(parents=True, exist_ok=True)
    maxims_path = SKILL / MAXIMS_FILE
    outputs = ((maxims_path, maxims_content), (skill_path, skill_content))
    previous = {
        path: (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else None
        for path, _ in outputs
    }
    staged: dict[Path, Path] = {}
    promoted: list[Path] = []
    try:
        for path, content in outputs:
            staged[path] = _stage_output(path, content)
        for path, _ in outputs:
            os.replace(staged[path], path)
            promoted.append(path)
    except Exception as promotion_error:
        rollback_errors: list[Exception] = []
        for path in reversed(promoted):
            try:
                _restore_output(path, previous[path])
            except Exception as error:
                rollback_errors.append(error)
        if rollback_errors:
            details = "; ".join(repr(error) for error in rollback_errors)
            raise RuntimeError(f"Output promotion failed and rollback was incomplete: {details}") from promotion_error
        raise
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)

    for obsolete in (SKILL / "index.md", SKILL / "maxims.md"):
        obsolete.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--epub", type=Path)
    parser.add_argument("--pdf", type=Path, help="Required for pinned PDF/EPUB comparison")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="oraculo-generator-") as tmp:
        epub = args.epub or Path(tmp) / "source.epub"
        if args.epub is None:
            urlretrieve(EPUB_URL, epub)
        if args.pdf is None:
            raise SystemExit("--pdf is required: validate PDF/EPUB equality before generation")
        generate(epub, args.pdf)
