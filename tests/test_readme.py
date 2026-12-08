from __future__ import annotations

import json
import hashlib
from pathlib import Path

from scripts.sanitize_epub import audit_epub

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"


def test_readme_uses_the_global_grey_book_card_facts() -> None:
    readme = README.read_text(encoding="utf-8")

    assert readme.startswith("# Oráculo Manual\n")
    for fact in (
        "*The Art of Worldly Wisdom*",
        "*Oráculo Manual y Arte de Prudencia*",
        "Baltasar Gracián (1601–1658)",
        "First published | 1647",
        "Joseph Jacobs (1892)",
        "Practical philosophy and conduct of life",
        "Prudence, discretion, and worldly wisdom",
        "PDF, EPUB, AZW3 (Kindle), Read Online — all free",
        "Public domain, as listed by Global Grey",
        "Gabriël Metsu - *Man Writing a Letter*",
        "https://www.globalgreyebooks.com/art-of-worldly-wisdom-ebook.html",
    ):
        assert fact in readme


def test_readme_has_exact_acknowledgement_and_discoverable_links() -> None:
    readme = README.read_text(encoding="utf-8")
    assert "## Acknowledgements" in readme
    assert (
        "This repository was inspired by AvantPrince <https://x.com/AvantPrince_> "
        "post <https://x.com/AvantPrince_/status/2129696378725040449>."
    ) in readme


def test_readme_documents_current_skill_layout_install_and_rg_lookup() -> None:
    readme = README.read_text(encoding="utf-8")

    assert "`oraculo-manual`" in readme and "**Oráculo Manual**" in readme
    assert "npx skills add iqdoctor/oraculo-manual --skill oraculo-manual --global --agent codex --yes" in readme
    assert "rg -n -A1 '^130\\.' skills/oraculo-manual/maxims.txt" in readme
    assert r"rg -n -A1 '^\d+\. Born to Command\.' skills/oraculo-manual/maxims.txt" in readme
    assert r"rg -n -A1 '^(1|6|21|38|61|102|139|196|199|242|281|285)\.' skills/oraculo-manual/maxims.txt" in readme
    assert "300 two-line records" in readme
    assert "one blank line between records" in readme
    assert "GitHub Flavored Markdown treats lines beginning with `N.` as ordered-list markers" in readme
    assert "DISABLE_TELEMETRY=1" in readme
    assert "does not by itself prove public listing or search discovery" in readme

    for path in (
        "skills/oraculo-manual/SKILL.md",
        "skills/oraculo-manual/maxims.txt",
        "docs/sources/SOURCES.md",
        "docs/sources/art-of-worldly-wisdom-joseph-jacobs-1892.pdf",
        "docs/standards/SKILL-AUTHORING.md",
        "docs/standards/SKILLS-SH-VERIFICATION.md",
    ):
        assert (ROOT / path).exists(), path

    for stale_path in (
        "skills/oraculo-manual/index.md",
        "skills/oraculo-manual/maxims.md",
        "docs/SOURCES.md",
        "docs/SKILLS-SH-VERIFICATION.md",
    ):
        assert stale_path not in readme


def test_readme_epub_inclusion_claim_tracks_the_validation_report() -> None:
    report_path = ROOT / "docs/sources/sanitized-epub-validation-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    readme = README.read_text(encoding="utf-8")
    assert "included only when its branding audit and exact-text proof pass" in readme
    assert "otherwise it is omitted, with the reason recorded in the [validation report]" in readme
    assert "https://www.globalgreyebooks.com/ebooks/baltasar-gracian_art-of-worldly-wisdom.epub" in readme

    candidate_path = ROOT / report["output"]
    source_url = report["source_urls"]["epub"]
    if report["included"]:
        assert report["status"] == "passed"
        semantic_proof = report["semantic_proof"]
        proof = semantic_proof["candidate"]
        assert candidate_path.is_file()
        candidate_sha256 = hashlib.sha256(candidate_path.read_bytes()).hexdigest()
        assert candidate_sha256 == report["sanitization"]["candidate_epub_sha256"]
        assert candidate_sha256 == proof["sha256"]
        audit_epub(candidate_path)
        assert proof["records"] == 300
        assert proof["matches_raw_epub"] is True
        assert proof["matches_raw_pdf"] is True
        assert proof["matches_complete_stream"] is True
        assert len(semantic_proof["entries"]) == 300
        assert all(entry["raw_epub_heading_match"] for entry in semantic_proof["entries"])
        assert all(entry["raw_epub_body_match"] for entry in semantic_proof["entries"])
    else:
        assert report["status"] == "omitted"
        assert not candidate_path.exists()
        assert isinstance(report.get("reason"), str) and report["reason"].strip()
        assert source_url in readme
