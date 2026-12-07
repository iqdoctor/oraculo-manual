#!/usr/bin/env python3
"""Generate the searchable Oráculo-Manual skill data from verified EPUB records."""
from __future__ import annotations

import argparse
import re
import tempfile
import sys
from pathlib import Path
from urllib.request import urlretrieve

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.extract_validate import EPUB_URL, parse_epub, sha256, EPUB_SHA256, compare
SKILL = ROOT / "skills" / "oraculo-manual"
# Short, non-quoted navigation metadata; cues are never used as source text.
CATEGORIES = [
    (("friend", "friendship", "companion"), "Choosing and managing friendships"),
    (("enemy", "rival", "hostile"), "Handling rivals and opposition"),
    (("reputation", "fame", "credit", "esteem"), "Reputation and public standing"),
    (("knowledge", "understand", "wise", "wisdom"), "Judgment, learning, and discernment"),
    (("speak", "speech", "word", "silence", "talk"), "Speech, silence, and communication"),
    (("time", "occasion", "opportunity", "season"), "Timing and opportunity"),
    (("prudence", "caution", "careful", "foresight"), "Prudence and careful action"),
    (("will", "desire", "passion", "temper"), "Self-command and personal conduct"),
    (("fortune", "luck", "success", "prosper"), "Fortune, success, and adversity"),
    (("appear", "seem", "show", "image"), "Appearance and public perception"),
    (("office", "court", "king", "prince", "authority"), "Power, office, and courtly life"),
    (("work", "act", "action", "effort"), "Effective action and execution"),
]

def cue(entry: dict) -> str:
    text = (entry["heading"] + " " + entry["body"][:500]).lower()
    for terms, label in CATEGORIES:
        if any(re.search(rf"\b{re.escape(term)}\w*\b", text) for term in terms):
            return label
    return "Practical judgment in everyday affairs"

def generate(epub: Path, pdf: Path | None = None) -> None:
    if pdf is None:
        raise ValueError("PDF input is required: validate PDF/EPUB equality before generation")
    if sha256(epub) != EPUB_SHA256:
        raise ValueError("Pinned EPUB SHA-256 mismatch")
    if pdf is not None:
        with tempfile.TemporaryDirectory(prefix="oraculo-compare-") as temp:
            report = compare(pdf, epub, Path(temp) / "report.json")
            if report["matches"] != 300 or not report["normalized_streams_equal"]:
                raise ValueError("PDF/EPUB comparator did not pass all 300 records")
    entries = parse_epub(epub)
    if len(entries) != 300 or [x["number"] for x in entries] != list(range(1, 301)):
        raise ValueError("EPUB must contain ordered maxims 1..300")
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
