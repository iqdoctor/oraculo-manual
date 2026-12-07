#!/usr/bin/env python3
"""Verify every maxim against the pinned Global Grey PDF and EPUB sources."""
from __future__ import annotations

import argparse
import hashlib
from html.parser import HTMLParser
import json
import re
import tempfile
import unicodedata
from pathlib import Path
from urllib.request import urlretrieve
from zipfile import ZipFile

import pdfplumber
import pdfminer

PDF_URL = "https://www.globalgreyebooks.com/ebooks/baltasar-gracian_art-of-worldly-wisdom.pdf"
EPUB_URL = "https://www.globalgreyebooks.com/ebooks/baltasar-gracian_art-of-worldly-wisdom.epub"
PDF_SHA256 = "0dc14e04ac8c7657ebe792d3b334c40d7c81b8d471ead4dc7def53ccdcfe3b5f"
EPUB_SHA256 = "20ad1dc8a5befe655a4eac3a3602af7e8b4b096b09d631a57065e84ed3625ab2"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text.replace("\u00a0", " "))
    return re.sub(r"[ \t\r\n\u00a0]+", " ", text).strip()


def stream_comparison(pdf_stream: str, epub_stream: str) -> tuple[bool, dict | None]:
    if pdf_stream == epub_stream:
        return True, None
    limit = min(len(pdf_stream), len(epub_stream))
    offset = next((i for i in range(limit) if pdf_stream[i] != epub_stream[i]), limit)
    return False, {
        "first_difference_offset": offset,
        "pdf_length": len(pdf_stream),
        "epub_length": len(epub_stream),
        "pdf_context": pdf_stream[max(0, offset - 40):offset + 80],
        "epub_context": epub_stream[max(0, offset - 40):offset + 80],
    }


class Paragraphs(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.paragraphs: list[str] = []
        self.current: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "p":
            self.current = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "p" and self.current is not None:
            self.paragraphs.append("".join(self.current))
            self.current = None

    def handle_data(self, data: str) -> None:
        if self.current is not None:
            self.current.append(data)


def parse_epub(path: Path) -> list[dict]:
    with ZipFile(path) as epub:
        parser = Paragraphs()
        parser.feed(epub.read("index_split_005.html").decode("utf-8"))
    paragraphs = parser.paragraphs
    entries = []
    i = 0
    while i < len(paragraphs):
        heading = normalize(paragraphs[i])
        match = re.match(r"^(\d{1,3})\.\s*(.+)$", heading)
        if not match:
            i += 1
            continue
        number = int(match.group(1))
        heading_paragraph = i + 1
        body_paragraphs = []
        body_paragraph_locations = []
        i += 1
        while i < len(paragraphs) and not re.match(r"^\s*\d{1,3}\.\s+", normalize(paragraphs[i])):
            paragraph = normalize(paragraphs[i])
            if paragraph == "THE END":
                break
            if paragraph:
                body_paragraphs.append(paragraph)
                body_paragraph_locations.append(i + 1)
            i += 1
        entries.append({"number": number, "heading": normalize(match.group(2)),
                        "body": normalize(" ".join(body_paragraphs)),
                        "location": {"file": "index_split_005.html",
                                     "heading_paragraph": heading_paragraph,
                                     "body_paragraphs": body_paragraph_locations}})
    return entries


def parse_pdf(path: Path) -> list[dict]:
    pages: list[tuple[int, str]] = []
    exclusions = []
    with pdfplumber.open(path) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            if "The Maxims" in text:
                text = text.split("The Maxims", 1)[1]
            if not pages and not text.strip():
                continue
            if page_number < 16:
                continue
            if "THE END" in text:
                text = text.split("THE END", 1)[0]
            kept = []
            for line_number, line in enumerate(text.splitlines(), start=1):
                value = normalize(line)
                if not value:
                    continue
                reason = None
                if re.fullmatch(r"\d{1,2}", value):
                    reason = "printed page-number-only line"
                elif page_number == 25 and value == "15F":
                    reason = "extractor-only 15F artifact"
                elif page_number == 25 and value == "16 Charles V.":
                    reason = "standalone source footnote"
                if reason:
                    exclusions.append({"page": page_number, "line": line_number,
                                       "text": value, "reason": reason})
                    continue
                kept.append((line, line_number))
            joined = ""
            for line, _ in kept:
                line = line.strip()
                # The only non-whitespace layout repair: join a physical line-wrap
                # hyphen before lowercase text; retain the lexical hyphen itself.
                if joined.endswith("-") and line[:1].islower():
                    joined += line
                else:
                    joined += (" " if joined else "") + line
            pages.append((page_number, joined))
    normalized_pages = [(page_number, normalize(text)) for page_number, text in pages]
    stream_parts = []
    page_offsets = []
    stream_offset = 0
    for page_number, text in normalized_pages:
        if not text:
            continue
        if stream_parts:
            stream_offset += 1  # one canonical space between page texts
        start = stream_offset
        stream_parts.append(text)
        stream_offset += len(text)
        page_offsets.append((start, stream_offset, page_number))
    stream = " ".join(stream_parts)
    starts = list(re.finditer(r"(?<!\S)(\d{1,3})\.\s+", stream))
    entries = []
    for index, match in enumerate(starts):
        number = int(match.group(1))
        end = starts[index + 1].start() if index + 1 < len(starts) else len(stream)
        if not 1 <= number <= 300:
            continue
        location_page = next((page for start, end, page in page_offsets
                              if start <= match.start() < end), None)
        entries.append({"number": number, "raw_record": stream[match.end():end].strip(),
                        "location": {"pages": [location_page] if location_page else []}})
    return entries, exclusions, stream


def compare(pdf_path: Path, epub_path: Path, report_path: Path) -> dict:
    pdf_hash, epub_hash = sha256(pdf_path), sha256(epub_path)
    if pdf_hash != PDF_SHA256 or epub_hash != EPUB_SHA256:
        raise ValueError(f"source hash mismatch: PDF={pdf_hash}, EPUB={epub_hash}")
    epub_entries = parse_epub(epub_path)
    pdf_entries, exclusions, pdf_stream = parse_pdf(pdf_path)
    if len(epub_entries) != 300 or [x["number"] for x in epub_entries] != list(range(1, 301)):
        raise ValueError("EPUB must contain exactly ordered records 1..300")
    if len(pdf_entries) != 300 or [x["number"] for x in pdf_entries] != list(range(1, 301)):
        raise ValueError("PDF must contain exactly ordered records 1..300")
    results = []
    for source, extracted in zip(epub_entries, pdf_entries):
        expected = normalize(f'{source["heading"]} {source["body"]}')
        actual = normalize(extracted["raw_record"])
        # A heading/body boundary in PDF is not structurally marked. The exact
        # source string match verifies the complete combined record without
        # attempting to infer a split inside the prose.
        matched = actual == expected
        results.append({"number": source["number"], "heading": source["heading"],
                        "heading_body_match": matched, "epub_location": source["location"],
                        "pdf_location": extracted["location"],
                        "epub_sha256": hashlib.sha256(expected.encode()).hexdigest(),
                        "pdf_sha256": hashlib.sha256(actual.encode()).hexdigest(),
                        "epub_chars": len(expected), "pdf_chars": len(actual),
                        "mismatch": None if matched else {"expected": expected, "actual": actual}})
    epub_stream = normalize(" ".join(
        f'{x["number"]}. {x["heading"]} {x["body"]}' for x in epub_entries))
    streams_equal, stream_mismatch = stream_comparison(pdf_stream, epub_stream)
    report = {"sources": {"pdf_url": PDF_URL, "pdf_sha256": pdf_hash,
                          "epub_url": EPUB_URL, "epub_sha256": epub_hash},
              "tools": {"python": "3.13", "pdfplumber": pdfplumber.__version__,
                        "pdfminer.six": pdfminer.__version__},
              "canonicalization": "NFC; NBSP to ASCII space; collapse ASCII space/tab/CR/LF/NBSP runs; trim record boundaries",
              "pdf_extraction_reconstruction": {
                  "line_wrap_hyphens": "Join a physical line-wrap newline after a lexical hyphen to a lowercase continuation; retain the hyphen.",
                  "exclusions": "Printed page-number-only lines; extractor-only 15F on PDF page 25; standalone 16 Charles V. footer on PDF page 25.",
              },
              "pdf_stream_chars": len(pdf_stream),
              "epub_stream_chars": len(epub_stream),
              "normalized_streams_equal": streams_equal,
              "stream_mismatch": stream_mismatch,
              "exclusions": exclusions, "matches": sum(x["heading_body_match"] for x in results),
              "entries": results}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--epub", type=Path)
    parser.add_argument("--report", type=Path, default=Path("docs/source-validation-report.json"))
    parser.add_argument("--check", action="store_true", help="compare source records and fail on mismatch")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="oraculo-source-") as temp:
        pdf = args.pdf or Path(temp) / "source.pdf"
        epub = args.epub or Path(temp) / "source.epub"
        if not args.pdf:
            urlretrieve(PDF_URL, pdf)
        if not args.epub:
            urlretrieve(EPUB_URL, epub)
        report = compare(pdf, epub, args.report)
    print(f"PDF/EPUB: {report['matches']}/300 record pairs; streams {report['pdf_stream_chars']} / {report['epub_stream_chars']} chars")
    return 0 if report["matches"] == 300 and report["normalized_streams_equal"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
