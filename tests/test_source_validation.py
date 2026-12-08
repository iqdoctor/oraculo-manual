from __future__ import annotations

import html
import json
import os
from pathlib import Path
import re
import sys
from urllib.request import urlretrieve
from zipfile import ZipFile

from pypdf import PdfReader
import pytest

# pytest's console entry point need not place the repository root on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.extract_validate import (
    EPUB_SHA256, EPUB_URL, PDF_SHA256, PDF_URL, compare, normalize,
    parse_epub, parse_pdf, sha256, stream_comparison, validate_numbering,
)
from scripts.sanitize_pdf import sanitize
from scripts.sanitize_epub import validate_derived_epub

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def source_files(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    temp = tmp_path_factory.mktemp("pinned-global-grey-sources")
    pdf_override = os.environ.get("ORACULO_PDF")
    epub_override = os.environ.get("ORACULO_EPUB")
    pdf = Path(pdf_override) if pdf_override else temp / "source.pdf"
    epub = Path(epub_override) if epub_override else temp / "source.epub"
    if not pdf_override:
        urlretrieve(PDF_URL, pdf)
    if not epub_override:
        urlretrieve(EPUB_URL, epub)
    assert sha256(pdf) == PDF_SHA256, f"PDF source hash mismatch: {pdf}"
    assert sha256(epub) == EPUB_SHA256, f"EPUB source hash mismatch: {epub}"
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


def test_embedded_epub_fixture_parses_heading_and_body(tmp_path: Path) -> None:
    fixture = tmp_path / "fixture.epub"
    with ZipFile(fixture, "w") as epub:
        epub.writestr("index_split_005.html", "<p>1. A fixture heading</p><p>A fixture body.</p>")
    assert parse_epub(fixture) == [{
        "number": 1,
        "heading": "A fixture heading",
        "body": "A fixture body.",
        "location": {
            "file": "index_split_005.html",
            "heading_paragraph": 1,
            "body_paragraphs": [2],
        },
    }]


def test_offline_pdf_parser_repairs_wrap_and_excludes_layout(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import scripts.extract_validate as validator
    class Page:
        def __init__(self, value: str): self.value = value
        def extract_text(self): return self.value
    class PDF:
        pages = [Page(""), *[Page("") for _ in range(22)], Page(""), Page("The Maxims\n1. A fixture head-\ning continues.\n15F\n16 Charles V.\n16\nTHE END")]
        def __enter__(self): return self
        def __exit__(self, *args): pass
    monkeypatch.setattr(validator.pdfplumber, "open", lambda path: PDF())
    entries, exclusions, stream = parse_pdf(tmp_path / "dummy.pdf")
    assert entries == [{"number": 1, "raw_record": "A fixture head-ing continues.", "location": {"pages": [25]}}]
    assert "15F" not in stream and "16 Charles V." not in stream and not stream.endswith("16")
    assert {item["text"] for item in exclusions} == {"15F", "16 Charles V.", "16"}


def test_offline_epub_fixture_keeps_source_boundaries_and_multipart_216(tmp_path: Path) -> None:
    maxims_path = ROOT / "skills" / "oraculo-manual" / "maxims.txt"
    maxim_lines = maxims_path.read_text(encoding="utf-8").splitlines()
    maxims = [line for line in maxim_lines if line]
    body = maxims[2 * (216 - 1) + 1]
    sentences = re.split(r"(?<=[.!?]) ", body)
    split = len(sentences) // 2
    assert 0 < split < len(sentences)
    first, second = " ".join(sentences[:split]), " ".join(sentences[split:])
    assert first + " " + second == body
    fixture = tmp_path / "multipart.epub"
    with ZipFile(fixture, "w") as epub:
        markup = ("<p>216. Be Expressive.</p>"
                  f"<p>{html.escape(first)}</p><p>{html.escape(second)}</p>"
                  "<p>217. Fixture next heading</p><p>Fixture next body.</p>")
        epub.writestr("index_split_005.html", markup)
    parsed = parse_epub(fixture)
    assert parsed[0]["heading"] == "Be Expressive."
    assert parsed[0]["body"] == body
    assert parsed[0]["location"]["heading_paragraph"] == 1
    assert parsed[0]["location"]["body_paragraphs"] == [2, 3]
    assert parsed[1]["heading"] == "Fixture next heading" and parsed[1]["body"] == "Fixture next body."


@pytest.fixture
def comparator_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    pdf, epub = tmp_path / "fixture.pdf", tmp_path / "fixture.epub"
    pdf.write_bytes(b"embedded pdf fixture")
    epub.write_bytes(b"embedded epub fixture")
    epub_entries = [
        {"number": number, "heading": f"Heading {number}", "body": f"Body {number}", "location": {}}
        for number in range(1, 301)
    ]
    pdf_entries = [
        {"number": entry["number"], "raw_record": f'{entry["heading"]} {entry["body"]}', "location": {}}
        for entry in epub_entries
    ]
    epub_stream = normalize(" ".join(
        f'{entry["number"]}. {entry["heading"]} {entry["body"]}' for entry in epub_entries
    ))
    state = {"epub_entries": epub_entries, "pdf_entries": pdf_entries, "epub_stream": epub_stream}
    monkeypatch.setattr("scripts.extract_validate.sha256", lambda path: PDF_SHA256 if path == pdf else EPUB_SHA256)
    monkeypatch.setattr("scripts.extract_validate.parse_epub", lambda path: state["epub_entries"])
    monkeypatch.setattr("scripts.extract_validate.parse_pdf", lambda path: (state["pdf_entries"], [], state["pdf_stream"]))
    state["pdf_stream"] = epub_stream
    return pdf, epub, state


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "reordered", "truncated", "out_of_range"])
def test_comparator_rejects_invalid_record_sequences(
    tmp_path: Path, comparator_fixture, mutation: str,
) -> None:
    _, epub, state = comparator_fixture
    entries = [dict(entry) for entry in state["epub_entries"]]
    if mutation == "missing":
        entries.pop(150)
    elif mutation == "duplicate":
        entries[150]["number"] = entries[149]["number"]
    elif mutation == "reordered":
        entries[149], entries[150] = entries[150], entries[149]
    elif mutation == "truncated":
        entries.pop()
    else:
        entries[-1]["number"] = 301
    state["epub_entries"] = entries
    with pytest.raises(ValueError, match="EPUB must contain exactly ordered records 1..300"):
        compare(comparator_fixture[0], epub, tmp_path / "report.json")


@pytest.mark.parametrize("punctuation", ["period", "comma"])
def test_comparator_detects_punctuation_and_truncated_record_changes(
    tmp_path: Path, comparator_fixture, punctuation: str,
) -> None:
    pdf, epub, state = comparator_fixture
    if punctuation == "period":
        state["pdf_entries"][0]["raw_record"] += "."
        state["pdf_stream"] += "."
    else:
        state["pdf_entries"][0]["raw_record"] = "Heading 1"
        state["pdf_stream"] = state["pdf_stream"].replace("Heading 1 Body 1", "Heading 1", 1)
    report = compare(pdf, epub, tmp_path / "report.json")
    assert report["matches"] == 299
    assert report["normalized_streams_equal"] is False


@pytest.mark.parametrize("numbers", [
    list(range(1, 300)),
    [1, 1, *range(3, 301)],
    [*range(1, 150), 151, 150, *range(152, 301)],
    [*range(1, 300), 301],
])
def test_validate_numbering_rejects_noncanonical_sequences(numbers: list[int]) -> None:
    with pytest.raises(ValueError, match="exactly ordered records 1..300"):
        validate_numbering([{"number": number} for number in numbers], "fixture")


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
        assert not re.search(r"global\s*grey|globalgreyebooks", new_page.extract_text() or "", re.IGNORECASE)
    metadata = clean.metadata or {}
    assert "global grey" not in str(metadata).lower()
    for page in clean.pages:
        assert not re.search(r"global\s*grey|globalgreyebooks", page.extract_text() or "", re.IGNORECASE)
        for annot_ref in page.get("/Annots", []):
            action = annot_ref.get_object().get("/A")
            assert not (action and "globalgreyebooks.com" in str(action.get("/URI", "")).lower())


def test_distributed_sanitized_pdf_has_no_visible_globalgrey_text() -> None:
    derivative = PdfReader(ROOT / "docs" / "sources" / "art-of-worldly-wisdom-joseph-jacobs-1892.pdf")
    assert len(derivative.pages) == 67
    metadata_ref = derivative.trailer["/Root"].get("/Metadata")
    if metadata_ref is not None:
        xmp = metadata_ref.get_object().get_data().decode("utf-8", errors="replace")
        assert not re.search(r"global\s*grey|globalgreyebooks", xmp, re.IGNORECASE)
    assert metadata_ref is None
    assert not re.search(r"global\s*grey|globalgreyebooks", str(derivative.metadata or ""), re.IGNORECASE)
    for page in derivative.pages:
        visible = page.extract_text() or ""
        assert not re.search(r"global\s*grey|globalgreyebooks", visible, re.IGNORECASE)
        for annot_ref in page.get("/Annots", []):
            action = annot_ref.get_object().get("/A")
            assert not (action and "globalgreyebooks.com" in str(action.get("/URI", "")).lower())
    first_page = derivative.pages[0]
    assert len(first_page.images) == 1  # retained title-page raster condition
    assert sum(len(page.images) for page in derivative.pages) == 1
    assert all(not page.images for page in derivative.pages[1:])


def test_tracked_sanitized_epub_matches_pinned_sources(source_files: tuple[Path, Path]) -> None:
    source_pdf, source_epub = source_files
    derivative = ROOT / "docs" / "sources" / "art-of-worldly-wisdom-joseph-jacobs-1892.epub"
    proof = validate_derived_epub(source_pdf, source_epub, derivative)
    assert proof["status"] == "passed"
    assert proof["raw_sources"]["baseline_record_matches"] == 300
    assert proof["raw_sources"]["baseline_pdf_stream_chars"] == proof["raw_sources"]["baseline_epub_stream_chars"] == 195304
    assert proof["raw_sources"]["baseline_streams_equal"] is True
    assert proof["candidate"]["records"] == 300
    assert proof["candidate"]["matches_raw_epub"] is True
    assert proof["candidate"]["matches_raw_pdf"] is True
    assert proof["candidate"]["matches_complete_stream"] is True
    assert len(proof["entries"]) == 300
    assert all(entry["raw_epub_match"] and entry["raw_pdf_match"] for entry in proof["entries"])
    assert proof["branding_audit"]["removed_branding_members"]


def test_tracked_sanitized_pdf_matches_retained_pinned_source_pages(
    source_files: tuple[Path, Path],
) -> None:
    source_pdf, _ = source_files
    original = PdfReader(source_pdf)
    derivative = PdfReader(ROOT / "docs" / "sources" / "art-of-worldly-wisdom-joseph-jacobs-1892.pdf")
    retained_source_pages = [
        page for index, page in enumerate(original.pages) if index not in (0, 2)
    ]
    assert len(retained_source_pages) == len(derivative.pages) == 67
    for clean_page, source_page in zip(derivative.pages, retained_source_pages):
        clean_text = normalize(clean_page.extract_text() or "")
        source_text = normalize(source_page.extract_text() or "")
        assert clean_text == source_text
