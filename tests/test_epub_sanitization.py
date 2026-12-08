from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZIP_STORED, ZipFile, ZipInfo

import pytest

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))
import scripts.sanitize_epub as sanitizer
from scripts.extract_validate import DEFAULT_REPORT, EPUB_SHA256, PDF_SHA256, normalize


def _entries() -> list[dict]:
    return [
        {
            "number": number,
            "heading": "Gracián’s Prudence" if number == 1 else f"Heading {number}",
            "body": "Ética — naïve counsel" if number == 1 else f"Body {number}",
            "location": {},
        }
        for number in range(1, 301)
    ]


def _write_epub(
    path: Path,
    *,
    branded: bool = True,
    unsafe_member: str | None = None,
    unreviewed_image: bool = False,
) -> None:
    entries = _entries()
    text = "".join(f"<p>{e['number']}. {e['heading']}</p><p>{e['body']}</p>" for e in entries)
    metadata = (
        "<dc:publisher>Global Grey ebooks</dc:publisher>"
        "<dc:description>https://www.globalgreyebooks.com/source</dc:description>"
        '<dc:identifier opf:scheme="URL">https://www.globalgreyebooks.com/book</dc:identifier>'
        '<meta name="cover" content="cover"/>'
        if branded else ""
    )
    manifest = (
        '<item id="titlepage" href="titlepage.xhtml" media-type="application/xhtml+xml"/>'
        '<item id="publisher" href="index_split_001.html" media-type="application/xhtml+xml"/>'
        '<item id="maxims" href="index_split_005.html" media-type="application/xhtml+xml"/>'
        '<item id="cover" href="cover.jpeg" media-type="image/jpeg"/>'
        '<item id="logo" href="images/image-1.png" media-type="image/png"/>'
        if branded else '<item id="maxims" href="index_split_005.html" media-type="application/xhtml+xml"/>'
    )
    if unreviewed_image:
        manifest += '<item id="unreviewed" href="images/unreviewed.png" media-type="image/png"/>'
    spine = (
        '<itemref idref="titlepage"/><itemref idref="publisher"/><itemref idref="maxims"/>'
        if branded else '<itemref idref="maxims"/>'
    )
    package = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:opf="http://www.idpf.org/2007/opf" '
        'version="2.0" unique-identifier="uid"><metadata><dc:title>Fixture Book</dc:title>'
        f'{metadata}</metadata><manifest>{manifest}</manifest><spine>{spine}</spine></package>'
    )
    with ZipFile(path, "w") as archive:
        mime = ZipInfo("mimetype")
        mime.compress_type = ZIP_STORED
        archive.writestr(mime, b"application/epub+zip")
        archive.writestr("META-INF/container.xml", (
            '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container" version="1.0">'
            '<rootfiles><rootfile full-path="content.opf" media-type="application/oebps-package+xml"/>'
            '</rootfiles></container>'
        ))
        archive.writestr("content.opf", package)
        archive.writestr("index_split_005.html", f"<html><body>{text}</body></html>")
        if branded:
            archive.writestr("titlepage.xhtml", '<html><body><img src="cover.jpeg"/></body></html>')
            archive.writestr("index_split_001.html", "Global Grey publisher page")
            archive.writestr("cover.jpeg", b"Global Grey Ebooks cover banner")
            archive.writestr("images/image-1.png", b"Global Grey logo image")
        if unreviewed_image:
            archive.writestr("images/unreviewed.png", b"unreviewed image bytes")
        if unsafe_member:
            archive.writestr(unsafe_member, b"unsafe")


def _install_derived_test_doubles(monkeypatch: pytest.MonkeyPatch, pdf: Path, raw_epub: Path) -> None:
    entries = _entries()
    pdf_entries = [
        {"number": e["number"], "raw_record": f'{e["heading"]} {e["body"]}', "location": {}}
        for e in entries
    ]
    stream = normalize(" ".join(f'{e["number"]}. {e["heading"]} {e["body"]}' for e in entries))
    actual_sha = sanitizer.sha256

    def fake_sha(path: Path) -> str:
        if path == pdf:
            return PDF_SHA256
        if path == raw_epub:
            return EPUB_SHA256
        return actual_sha(path)

    monkeypatch.setattr(sanitizer, "sha256", fake_sha)
    monkeypatch.setattr(sanitizer, "parse_epub", lambda _path: [dict(e) for e in entries])
    monkeypatch.setattr(sanitizer, "parse_pdf", lambda _path: (pdf_entries, [], stream))
    monkeypatch.setattr(sanitizer, "compare", lambda *_args: {
        "sources": {"pdf_sha256": PDF_SHA256, "epub_sha256": EPUB_SHA256},
        "matches": 300,
        "normalized_streams_equal": True,
        "pdf_stream_chars": len(stream),
        "epub_stream_chars": len(stream),
    })


def _copy_candidate(_source: Path, destination: Path, source: Path) -> dict:
    destination.write_bytes(source.read_bytes())
    return {"candidate_epub_sha256": hashlib.sha256(destination.read_bytes()).hexdigest()}


def test_sanitizer_removes_branding_and_keeps_epub_structure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source, output = tmp_path / "source.epub", tmp_path / "clean.epub"
    _write_epub(source, branded=True)
    monkeypatch.setattr(sanitizer, "EPUB_SHA256", hashlib.sha256(source.read_bytes()).hexdigest())

    result = sanitizer.sanitize_epub(source, output)

    assert result["candidate_epub_sha256"] == hashlib.sha256(output.read_bytes()).hexdigest()
    assert result["audit"]["member_count"] == 4
    with ZipFile(output) as archive:
        assert archive.namelist()[0] == "mimetype"
        assert archive.getinfo("mimetype").compress_type == ZIP_STORED
        assert archive.read("mimetype") == b"application/epub+zip"
        assert "META-INF/container.xml" in archive.namelist()
        assert not sanitizer.REMOVED_MEMBERS.intersection(archive.namelist())
        assert archive.testzip() is None
        package = ET.fromstring(archive.read("content.opf"))
        assert package.find("opf:manifest", sanitizer.NS) is not None
        assert package.find("opf:spine", sanitizer.NS) is not None
        assert all(not sanitizer.BRANDING_BYTES.search(archive.read(name)) for name in archive.namelist())
        assert b"index_split_005.html" in archive.read("content.opf")


def test_epub_path_traversal_is_rejected(tmp_path: Path) -> None:
    unsafe = tmp_path / "unsafe.epub"
    with ZipFile(unsafe, "w") as archive:
        info = ZipInfo("mimetype")
        info.compress_type = ZIP_STORED
        archive.writestr(info, b"application/epub+zip")
        archive.writestr("../escape.txt", b"outside")
    with pytest.raises(ValueError, match="unsafe EPUB member path"):
        sanitizer.audit_epub(unsafe)


def test_raw_source_report_default_uses_sources_directory() -> None:
    assert DEFAULT_REPORT == Path("docs/sources/source-validation-report.json")
    assert sanitizer._display_path(ROOT / "docs/sources/source-validation-report.json") == "docs/sources/source-validation-report.json"


def test_residual_branding_in_candidate_fails_audit(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.epub"
    _write_epub(candidate, branded=False)
    with ZipFile(candidate, "a") as archive:
        archive.writestr("publisher-note.txt", "Global Grey".encode())
    with pytest.raises(ValueError, match="retains Global Grey branding"):
        sanitizer.audit_epub(candidate)


@pytest.mark.parametrize("encoded", ["Global&#32;Grey", "Global&amp;#32;Grey", "Global%20Grey"])
def test_entity_or_url_encoded_branding_in_text_fails_audit(tmp_path: Path, encoded: str) -> None:
    candidate = tmp_path / "candidate.epub"
    _write_epub(candidate, branded=False)
    with ZipFile(candidate, "a") as archive:
        archive.writestr("publisher-note.xhtml", f"<p>{encoded}</p>")
    with pytest.raises(ValueError, match="text member retains encoded Global Grey branding"):
        sanitizer.audit_epub(candidate)


def test_unreviewed_image_fails_closed(tmp_path: Path) -> None:
    candidate = tmp_path / "candidate.epub"
    _write_epub(candidate, branded=False, unreviewed_image=True)
    with pytest.raises(ValueError, match="unreviewed or modified image"):
        sanitizer.audit_epub(candidate)


def test_malformed_epub_zip_is_rejected(tmp_path: Path) -> None:
    candidate = tmp_path / "malformed.epub"
    candidate.write_bytes(b"not a ZIP archive")
    with pytest.raises(ValueError, match="malformed EPUB ZIP"):
        sanitizer.audit_epub(candidate)


def test_candidate_proof_compares_all_records_and_streams_to_both_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf, raw_epub, candidate = tmp_path / "source.pdf", tmp_path / "source.epub", tmp_path / "candidate.epub"
    pdf.write_bytes(b"mock pinned PDF")
    raw_epub.write_bytes(b"mock pinned EPUB")
    _write_epub(candidate, branded=False)
    _install_derived_test_doubles(monkeypatch, pdf, raw_epub)

    report = sanitizer.validate_derived_epub(pdf, raw_epub, candidate)

    assert report["status"] == "passed"
    assert report["raw_sources"]["baseline_record_matches"] == 300
    assert report["candidate"]["records"] == 300
    assert report["candidate"]["matches_raw_epub"] is True
    assert report["candidate"]["matches_raw_pdf"] is True
    assert report["candidate"]["matches_complete_stream"] is True
    assert report["candidate"]["sha256"] == hashlib.sha256(candidate.read_bytes()).hexdigest()
    assert len(report["entries"]) == 300


def test_candidate_proof_rejects_mutated_record(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pdf, raw_epub, candidate = tmp_path / "source.pdf", tmp_path / "source.epub", tmp_path / "candidate.epub"
    pdf.write_bytes(b"mock pinned PDF")
    raw_epub.write_bytes(b"mock pinned EPUB")
    _write_epub(candidate, branded=False)
    _install_derived_test_doubles(monkeypatch, pdf, raw_epub)
    original = sanitizer.parse_epub

    def changed(path: Path) -> list[dict]:
        values = original(path)
        if path == candidate:
            values[100]["body"] += ","
        return values

    monkeypatch.setattr(sanitizer, "parse_epub", changed)
    with pytest.raises(ValueError, match="record 101 differs"):
        sanitizer.validate_derived_epub(pdf, raw_epub, candidate)


def test_candidate_proof_rejects_heading_body_boundary_shift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf, raw_epub, candidate = tmp_path / "source.pdf", tmp_path / "source.epub", tmp_path / "candidate.epub"
    pdf.write_bytes(b"mock pinned PDF")
    raw_epub.write_bytes(b"mock pinned EPUB")
    _write_epub(candidate, branded=False)
    _install_derived_test_doubles(monkeypatch, pdf, raw_epub)
    original = sanitizer.parse_epub

    def shifted(path: Path) -> list[dict]:
        values = original(path)
        if path == candidate:
            values[0]["heading"] += " Ética —"
            values[0]["body"] = "naïve counsel"
        return values

    monkeypatch.setattr(sanitizer, "parse_epub", shifted)
    with pytest.raises(ValueError, match="heading or body 1 differs"):
        sanitizer.validate_derived_epub(pdf, raw_epub, candidate)


def test_validation_failure_does_not_create_or_replace_final_epub(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf, raw_epub = tmp_path / "source.pdf", tmp_path / "source.epub"
    pdf.write_bytes(b"mock PDF")
    raw_epub.write_bytes(b"mock EPUB")
    _install_derived_test_doubles(monkeypatch, pdf, raw_epub)
    candidate_source = tmp_path / "clean.epub"
    _write_epub(candidate_source, branded=False)
    output = tmp_path / "published.epub"
    report_path = tmp_path / "derived-report.json"
    original_output = b"previous verified artifact"
    output.write_bytes(original_output)
    monkeypatch.setattr(sanitizer, "sanitize_epub", lambda raw, destination: _copy_candidate(raw, destination, candidate_source))
    monkeypatch.setattr(sanitizer, "validate_derived_epub", lambda *_args: (_ for _ in ()).throw(ValueError("exact text mismatch")))

    result = sanitizer.sanitize_and_publish(pdf, raw_epub, output, tmp_path / "raw.json", report_path)

    assert result["included"] is False
    assert output.read_bytes() == original_output
    assert not report_path.exists()  # prior output has no report to overwrite
    failure = tmp_path / "derived-report-failed-attempt.json"
    assert json.loads(failure.read_text())["reason"] == "exact text mismatch"


def test_malformed_epub_xml_is_omitted_without_promoting_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf, raw_epub = tmp_path / "source.pdf", tmp_path / "source.epub"
    pdf.write_bytes(b"mock PDF")
    raw_epub.write_bytes(b"mock EPUB")
    _install_derived_test_doubles(monkeypatch, pdf, raw_epub)
    with ZipFile(raw_epub, "w") as archive:
        info = ZipInfo("mimetype")
        info.compress_type = ZIP_STORED
        archive.writestr(info, b"application/epub+zip")
        archive.writestr("META-INF/container.xml", "<container><rootfile>")
    monkeypatch.setattr(sanitizer, "sha256", lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest())
    monkeypatch.setattr(sanitizer, "EPUB_SHA256", hashlib.sha256(raw_epub.read_bytes()).hexdigest())

    output, report_path = tmp_path / "published.epub", tmp_path / "derived-report.json"
    result = sanitizer.sanitize_and_publish(pdf, raw_epub, output, tmp_path / "raw.json", report_path)

    assert result["included"] is False
    assert "malformed EPUB XML" in result["reason"]
    assert not output.exists()
    assert json.loads(report_path.read_text())["included"] is False


def test_unexpected_error_surfaces_without_touching_verified_artifact_or_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf, raw_epub = tmp_path / "source.pdf", tmp_path / "source.epub"
    pdf.write_bytes(b"mock PDF")
    raw_epub.write_bytes(b"mock EPUB")
    _install_derived_test_doubles(monkeypatch, pdf, raw_epub)
    candidate_source = tmp_path / "clean.epub"
    _write_epub(candidate_source, branded=False)
    output, report_path = tmp_path / "published.epub", tmp_path / "derived-report.json"
    prior_output = b"previous verified artifact"
    prior_report = b'{"status":"passed","included":true}\n'
    output.write_bytes(prior_output)
    report_path.write_bytes(prior_report)
    monkeypatch.setattr(sanitizer, "sanitize_epub", lambda raw, destination: _copy_candidate(raw, destination, candidate_source))
    monkeypatch.setattr(sanitizer, "validate_derived_epub", lambda *_args: (_ for _ in ()).throw(RuntimeError("programming defect")))

    with pytest.raises(RuntimeError, match="programming defect"):
        sanitizer.sanitize_and_publish(pdf, raw_epub, output, tmp_path / "raw.json", report_path)

    assert output.read_bytes() == prior_output
    assert report_path.read_bytes() == prior_report
    assert not (tmp_path / "derived-report-failed-attempt.json").exists()


def test_report_promotion_failure_rolls_back_epub_and_reports_omission(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    pdf, raw_epub = tmp_path / "source.pdf", tmp_path / "source.epub"
    pdf.write_bytes(b"mock PDF")
    raw_epub.write_bytes(b"mock EPUB")
    _install_derived_test_doubles(monkeypatch, pdf, raw_epub)
    candidate_source = tmp_path / "clean.epub"
    _write_epub(candidate_source, branded=False)
    output = tmp_path / "published.epub"
    report_path = tmp_path / "derived-report.json"
    prior_output = b"previous verified artifact"
    prior_report = json.dumps({"status": "passed", "included": True, "candidate": "old"}).encode()
    output.write_bytes(prior_output)
    report_path.write_bytes(prior_report)
    monkeypatch.setattr(sanitizer, "sanitize_epub", lambda raw, destination: _copy_candidate(raw, destination, candidate_source))
    monkeypatch.setattr(sanitizer, "validate_derived_epub", lambda *_args: {"status": "passed", "candidate": {"sha256": "test"}})
    real_replace = sanitizer.os.replace
    fail_report_promotion = {"armed": True}

    def replace_once(source: str | Path, destination: str | Path) -> None:
        if Path(destination) == report_path and fail_report_promotion["armed"]:
            fail_report_promotion["armed"] = False
            raise OSError("simulated report promotion failure")
        real_replace(source, destination)

    monkeypatch.setattr(sanitizer.os, "replace", replace_once)

    result = sanitizer.sanitize_and_publish(pdf, raw_epub, output, tmp_path / "raw.json", report_path)

    assert result["included"] is False
    assert output.read_bytes() == prior_output
    assert report_path.read_bytes() == prior_report
    failure = tmp_path / "derived-report-failed-attempt.json"
    failed_attempt = json.loads(failure.read_text())
    assert failed_attempt["included"] is False
    assert "simulated report promotion failure" in failed_attempt["reason"]
