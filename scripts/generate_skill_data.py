#!/usr/bin/env python3
"""Generate the searchable Oráculo-Manual skill data from verified EPUB records."""
from __future__ import annotations

import argparse
import re
import tempfile
import sys
import json
from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.extract_validate import (
    EPUB_URL, parse_epub, sha256, EPUB_SHA256, compare, validate_numbering,
)
SKILL = ROOT / "skills" / "oraculo-manual"
# Curated, non-quoted navigation metadata; independent of source wording.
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

def validate_context_cues() -> None:
    if set(CONTEXT_CUES) != {str(number) for number in range(1, 301)}:
        raise ValueError("Context cue map must cover exactly maxim numbers 1..300")
    if not set(CONTEXT_CUES.values()) <= ALLOWED_CUES:
        raise ValueError("Context cue map contains an unsupported label")

def cue(entry: dict) -> str:
    return CONTEXT_CUES[str(entry["number"])]

def generate(epub: Path, pdf: Path | None = None) -> None:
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
    records, index = [], ["# Maxim index", "", "Context cues are brief navigation metadata, not quotations or substitutes for the source text.", ""]
    for e in entries:
        title = e["heading"]
        body = e["body"]
        records.extend((f'{e["number"]}. {title}', body))
        index.append(f'{e["number"]}. **{title}** — {cue(e)}')
    SKILL.mkdir(parents=True, exist_ok=True)
    (SKILL / "maxims.md").write_text("\n".join(records) + "\n", encoding="utf-8")
    (SKILL / "index.md").write_text("\n".join(index) + "\n", encoding="utf-8")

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
