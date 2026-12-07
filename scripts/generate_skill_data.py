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
from scripts.extract_validate import (
    EPUB_URL, parse_epub, sha256, EPUB_SHA256, compare, validate_numbering,
)
SKILL = ROOT / "skills" / "oraculo-manual"
# Short, non-quoted navigation metadata; cues are never used as source text.
CATEGORIES = [
    (("friend", "friendship", "companion", "company", "famili", "intercourse", "social", "goodwill", "sympathy", "another", "others", "people", "human", "obliging", "attractive", "genial", "sociable"), "Social relations and community"),
    (("enemy", "rival", "hostile", "oppos", "opponent", "contradict", "war", "victor", "conflict", "advers", "injur", "contempt", "raillery"), "Handling conflict and opposition"),
    (("work", "act", "action", "effort", "application", "ability", "task", "undertak", "utilis", "utiliz", "use", "create", "make", "finish", "instrument", "resources", "resource", "mode", "method", "path", "way", "intensity", "extent", "perform", "handle", "join in", "play", "skill", "cultivate", "practice", "practise", "manage", "deal"), "Effective action and execution"),
    (("reputation", "fame", "credit", "esteem", "dignity", "scandal", "dislik", "notoriety", "censorious", "bore", "complain", "seen doing", "black list", "praise", "parade", "respect"), "Reputation and public standing"),
    (("knowledge", "intellect", "intelligence", "understand", "wise", "wisdom", "judg", "observation", "think", "teach", "learn", "know", "discern", "information", "hint", "sagacity", "reason", "mind", "comprehend", "discover", "test", "intention", "view", "ideal", "imagination", "believe", "appreciate", "taste", "see", "eyes", "recognise", "recognize", "recognition"), "Judgment, learning, and discernment"),
    (("speak", "speech", "word", "silence", "talk", "conversation", "express", "explain", "ask", "listen", "truth", "secret", "sarcasm", "jest", "joke", "paradox", "say", "tell", "censorious", "scandal-monger"), "Speech, silence, and communication"),
    (("time", "occasion", "opportunity", "season", "wait", "moment", "age", "begin", "end", "ripe", "early", "betimes", "hurry", "renew", "withdraw", "finish", "entering", "enter", "long life", "day", "first", "final", "beforehand", "meanwhile"), "Timing and opportunity"),
    (("prudence", "caution", "careful", "foresight", "avoid", "beware", "prevent", "control", "refuse", "never", "moderate", "reserve", "guard", "safe", "risk", "mistake", "fault", "folly", "discretion", "worry", "anticipate", "care", "watch", "trust", "lightly", "naught", "not always", "not be", "do not", "don't", "neither", "rather", "unless"), "Prudence and careful action"),
    (("will", "desire", "passion", "temper", "self", "heart", "feeling", "impulse", "resolute", "vacillat", "patience", "calm", "composure", "reticence", "reticent", "firmly", "obstinacy", "eccentric", "modest", "affect", "character", "disposition", "attitude", "spirit"), "Self-command and personal conduct"),
    (("fortune", "luck", "success", "prosper", "lucky", "unlucky", "excel", "excellent", "greatness", "merit", "star", "advantage", "favour", "favor", "benefit", "fortunate", "highest point", "acme", "excellence"), "Fortune, success, and adversity"),
    (("appear", "seem", "show", "image", "expectation", "seen", "display", "visible", "elegance", "presence", "impression", "brilliance", "fine and noble", "grace", "behaviour", "behavior", "manner", "style", "dress", "bearer"), "Appearance and public perception"),
    (("office", "court", "king", "prince", "authority", "superior", "command", "leader", "position", "influence", "master", "minister", "callings", "calling", "employment", "occupations", "under you", "post yourself", "responsible", "responsibility", "ruling", "power", "trader", "price"), "Power, office, and courtly life"),
    (("character", "nature", "rectitude", "fault", "spotless", "goodness", "noble", "decency", "virtue", "moral", "honour", "honor", "generosity", "courteous", "courtesy", "folly", "fools", "fool", "kind", "obligation", "disposition", "blunder", "error", "nobility", "qualities", "quality", "exaggerate"), "Character, conduct, and values"),
]

def cue(entry: dict) -> str:
    text = entry["heading"].lower()
    for terms, label in CATEGORIES:
        if any(re.search(rf"\b{re.escape(term)}\w*\b", text) for term in terms):
            return label
    return "Practical judgment in everyday affairs"

def generate(epub: Path, pdf: Path | None = None) -> None:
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
