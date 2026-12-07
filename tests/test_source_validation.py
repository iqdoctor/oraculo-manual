from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from urllib.request import urlretrieve

from pypdf import PdfReader
import pytest

# pytest's console entry point need not place the repository root on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.extract_validate import (
    EPUB_URL, PDF_URL, compare, normalize, stream_comparison,
)
from scripts.sanitize_pdf import sanitize


@pytest.fixture(scope="session")
def source_files(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    temp = tmp_path_factory.mktemp("pinned-global-grey-sources")
    pdf = Path(os.environ["ORACULO_PDF"]) if os.environ.get("ORACULO_PDF") else temp / "source.pdf"
    epub = Path(os.environ["ORACULO_EPUB"]) if os.environ.get("ORACULO_EPUB") else temp / "source.epub"
    if not os.environ.get("ORACULO_PDF"):
        urlretrieve(PDF_URL, pdf)
    if not os.environ.get("ORACULO_EPUB"):
        urlretrieve(EPUB_URL, epub)
    return pdf, epub


def test_real_sources_match_all_300_pairs(tmp_path: Path, source_files: tuple[Path, Path]) -> None:
    pdf, epub = source_files
    report_file = tmp_path / "report.json"
    report = compare(pdf, epub, report_file)
    assert report["matches"] == 300
    assert report["pdf_stream_chars"] == report["epub_stream_chars"] == 195304
    assert report["normalized_streams_equal"] is True
    assert report["stream_mismatch"] is None
    assert all(entry["heading_body_match"] for entry in report["entries"])
    assert len(report["entries"]) == 300
    assert report_file.exists()
    saved = json.loads(report_file.read_text())
    assert saved["entries"][215]["epub_chars"] > 600  # both paragraphs of maxim 216
    entries = saved["entries"]
    assert entries[0]["epub_location"]["heading_paragraph"] < entries[0]["epub_location"]["body_paragraphs"][0]
    assert entries[0]["pdf_location"]["pages"] == [16]
    assert entries[-1]["epub_location"]["heading_paragraph"] < entries[-1]["epub_location"]["body_paragraphs"][0]
    assert entries[-1]["pdf_location"]["pages"] == [69]
    assert len(entries[215]["epub_location"]["body_paragraphs"]) == 2
    assert entries[215]["pdf_location"]["pages"]
    assert "canonicalization" in saved and "pdf_extraction_reconstruction" in saved
    assert "retain the hyphen" in saved["pdf_extraction_reconstruction"]["line_wrap_hyphens"]


def test_normalization_does_not_change_punctuation_or_hyphens() -> None:
    assert normalize("  under-estimating\u00a0") == "under-estimating"
    assert normalize("“Case”—and apostrophe’s") == "“Case”—and apostrophe’s"


def test_stream_comparison_detects_content_and_length_differences() -> None:
    assert stream_comparison("same text", "same text") == (True, None)
    equal, mismatch = stream_comparison("same text", "same texts")
    assert equal is False
    assert mismatch == {
        "first_difference_offset": len("same text"),
        "pdf_length": len("same text"),
        "epub_length": len("same texts"),
        "pdf_context": "same text",
        "epub_context": "same texts",
    }


def test_sanitized_pdf_preserves_retained_pages_and_removes_globalgrey(
    tmp_path: Path, source_files: tuple[Path, Path],
) -> None:
    source_pdf, _ = source_files
    output = tmp_path / "clean.pdf"
    sanitize(source_pdf, output)
    original, clean = PdfReader(source_pdf), PdfReader(output)
    assert len(clean.pages) == 67
    expected_pages = [i for i in range(len(original.pages)) if i not in (0, 2)]
    for new_page, old_index in zip(clean.pages, expected_pages):
        assert normalize(new_page.extract_text() or "") == normalize(original.pages[old_index].extract_text() or "")
    metadata = clean.metadata or {}
    assert "global grey" not in str(metadata).lower()
    for page in clean.pages:
        for annot_ref in page.get("/Annots", []):
            action = annot_ref.get_object().get("/A")
            assert not (action and "globalgreyebooks.com" in str(action.get("/URI", "")).lower())
