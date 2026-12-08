#!/usr/bin/env python3
"""Create and prove a debranded derivative of the pinned Global Grey EPUB.

The upstream EPUB remains a temporary comparison input. The output is promoted
only after the unchanged raw-source comparator, branding audit, and independent
candidate-vs-PDF/EPUB record and full-stream checks all pass.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tempfile
from urllib.parse import unquote, urlsplit
from urllib.request import urlretrieve
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.extract_validate import (
    EPUB_SHA256,
    EPUB_URL,
    PDF_SHA256,
    PDF_URL,
    compare,
    normalize,
    parse_epub,
    parse_pdf,
    sha256,
    validate_numbering,
)

DEFAULT_OUTPUT = ROOT / "docs/sources/art-of-worldly-wisdom-joseph-jacobs-1892.epub"
DEFAULT_RAW_REPORT = ROOT / "docs/sources/source-validation-report.json"
DEFAULT_DERIVED_REPORT = ROOT / "docs/sources/sanitized-epub-validation-report.json"

CONTAINER_NS = "urn:oasis:names:tc:opendocument:xmlns:container"
OPF_NS = "http://www.idpf.org/2007/opf"
DC_NS = "http://purl.org/dc/elements/1.1/"
NS = {"container": CONTAINER_NS, "opf": OPF_NS, "dc": DC_NS}
ET.register_namespace("", OPF_NS)
ET.register_namespace("dc", DC_NS)
ET.register_namespace("opf", OPF_NS)
ET.register_namespace("dcterms", "http://purl.org/dc/terms/")
ET.register_namespace("xsi", "http://www.w3.org/2001/XMLSchema-instance")
ET.register_namespace("calibre", "http://calibre.kovidgoyal.net/2009/metadata")

BRANDING_BYTES = re.compile(rb"global[\s._-]*(?:grey|greyebooks)(?:\.com)?", re.IGNORECASE)
BRANDING_TEXT = re.compile(r"global[\s._-]*(?:grey|greyebooks)(?:\.com)?", re.IGNORECASE)
TEXT_SUFFIXES = {".css", ".html", ".htm", ".json", ".ncx", ".opf", ".rdf", ".svg", ".txt", ".xhtml", ".xml"}
IMAGE_SUFFIXES = {".gif", ".jpeg", ".jpg", ".png", ".svg", ".webp"}

# The source cover image has a large visible “Global Grey Ebooks” banner, while
# image-1.png is the Global Grey logo. Both are removed. This one embedded title
# image was visually inspected: it contains only the book title and author.
RETAINED_MEDIA_SHA256 = {
    "images/image.png": "b79fbf533d1c80d187ddce5abe3bdc9b115039ea572a3a464bd64f3482ac061b",
}
REMOVED_MEMBERS = {
    "cover.jpeg",             # visible Global Grey cover banner
    "titlepage.xhtml",        # references the branded cover
    "index_split_001.html",   # publisher/site/logotype page
    "images/image-1.png",     # Global Grey logo
}


def _safe_member(name: str) -> str:
    """Validate an EPUB member name and return its canonical POSIX path."""
    if not name or "\\" in name or name.startswith("/"):
        raise ValueError(f"unsafe EPUB member path: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise ValueError(f"unsafe EPUB member path: {name!r}")
    canonical = path.as_posix()
    if canonical != name:
        raise ValueError(f"non-canonical EPUB member path: {name!r}")
    return canonical


def _resolve_href(package_path: str, href: str) -> str:
    parts = urlsplit(href)
    if parts.scheme or parts.netloc:
        raise ValueError(f"external reference in EPUB manifest: {href!r}")
    decoded_path = unquote(parts.path)
    if not decoded_path or "\\" in decoded_path or decoded_path.startswith("/"):
        raise ValueError(f"unsafe EPUB manifest reference: {href!r}")
    base = PurePosixPath(package_path).parent
    resolved = PurePosixPath(base, decoded_path)
    if any(part in ("", ".", "..") for part in resolved.parts):
        raise ValueError(f"unsafe EPUB manifest reference: {href!r}")
    return _safe_member(resolved.as_posix())


def _decode_encodings(value: str) -> str:
    """Decode nested entity and URL encodings before checking visible text."""
    for _ in range(16):
        decoded = html.unescape(unquote(value))
        if decoded == value:
            return decoded
        value = decoded
    raise ValueError("EPUB text contains excessive nested entity/URL encoding")


def _text_member(name: str, data: bytes) -> str | None:
    if PurePosixPath(name).suffix.lower() not in TEXT_SUFFIXES:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"EPUB text member is not valid UTF-8: {name}") from error


def _read_epub(path: Path) -> tuple[list[ZipInfo], dict[str, bytes], str, ET.Element]:
    try:
        with ZipFile(path) as archive:
            infos = archive.infolist()
            names = [info.filename for info in infos]
            if not infos or names[0] != "mimetype":
                raise ValueError("EPUB mimetype must be the first ZIP member")
            if len(names) != len(set(names)):
                raise ValueError("EPUB contains duplicate ZIP member names")
            for info in infos:
                _safe_member(info.filename)
                mode = info.external_attr >> 16
                if mode and (mode & 0o170000) == 0o120000:
                    raise ValueError(f"EPUB symlink members are not allowed: {info.filename}")
            if infos[0].compress_type != ZIP_STORED:
                raise ValueError("EPUB mimetype must be stored without compression")
            if archive.read("mimetype") != b"application/epub+zip":
                raise ValueError("EPUB mimetype member has unexpected content")
            if archive.testzip() is not None:
                raise ValueError("EPUB ZIP CRC validation failed")
            if "META-INF/container.xml" not in names:
                raise ValueError("EPUB is missing META-INF/container.xml")
            container = ET.fromstring(archive.read("META-INF/container.xml"))
            rootfile = container.find(".//container:rootfile", NS)
            if rootfile is None or not rootfile.get("full-path"):
                raise ValueError("EPUB container has no package document")
            package_path = _safe_member(rootfile.attrib["full-path"])
            if package_path not in names:
                raise ValueError("EPUB package document is missing")
            package = ET.fromstring(archive.read(package_path))
            if package.tag != f"{{{OPF_NS}}}package":
                raise ValueError("EPUB package document has an unexpected root element")
            data = {name: archive.read(name) for name in names}
            return infos, data, package_path, package
    except BadZipFile as error:
        raise ValueError(f"malformed EPUB ZIP: {error}") from error
    except ET.ParseError as error:
        raise ValueError(f"malformed EPUB XML: {error}") from error


def audit_epub(path: Path) -> dict:
    """Verify EPUB structure, safe paths, debranding, and remaining media."""
    infos, data, package_path, package = _read_epub(path)
    archive_names = [info.filename for info in infos]
    retained_branding_members = sorted(REMOVED_MEMBERS.intersection(archive_names))
    if retained_branding_members:
        raise ValueError(f"EPUB retains known branded members: {retained_branding_members}")
    media: list[dict] = []

    manifest = package.find("opf:manifest", NS)
    spine = package.find("opf:spine", NS)
    if manifest is None or spine is None:
        raise ValueError("EPUB package must contain a manifest and spine")
    item_by_id = {item.get("id"): item for item in manifest.findall("opf:item", NS)}
    if None in item_by_id or len(item_by_id) != len(manifest.findall("opf:item", NS)):
        raise ValueError("EPUB manifest item IDs must be unique and non-empty")
    for item in item_by_id.values():
        href = item.get("href")
        if not href:
            raise ValueError("EPUB manifest item has no href")
        member = _resolve_href(package_path, href)
        if member not in data:
            raise ValueError(f"EPUB manifest references missing member: {href}")
    for itemref in spine.findall("opf:itemref", NS):
        if itemref.get("idref") not in item_by_id:
            raise ValueError("EPUB spine references a missing manifest item")

    referenced_media: set[str] = set()
    for item in item_by_id.values():
        media_type = (item.get("media-type") or "").lower()
        if not media_type.startswith("image/"):
            continue
        member = _resolve_href(package_path, item.attrib["href"])
        referenced_media.add(member)
        digest = hashlib.sha256(data[member]).hexdigest()
        if RETAINED_MEDIA_SHA256.get(member) != digest:
            raise ValueError(f"unreviewed or modified image remains in EPUB: {member}")
        media.append({"path": member, "sha256": digest,
                      "review": "visually inspected; book title and author only"})

    for member in archive_names:
        if PurePosixPath(member).suffix.lower() in IMAGE_SUFFIXES and member not in referenced_media:
            raise ValueError(f"unreferenced image remains in EPUB: {member}")

    archive_comment = b""
    with ZipFile(path) as archive:
        archive_comment = archive.comment
    if BRANDING_BYTES.search(archive_comment):
        raise ValueError("EPUB ZIP comment retains Global Grey branding")
    for info in infos:
        if BRANDING_TEXT.search(_decode_encodings(info.filename)):
            raise ValueError(f"EPUB member name retains Global Grey branding: {info.filename}")
        if BRANDING_BYTES.search(info.comment) or BRANDING_BYTES.search(info.extra):
            raise ValueError(f"EPUB ZIP metadata retains Global Grey branding: {info.filename}")
        if BRANDING_BYTES.search(data[info.filename]):
            raise ValueError(f"EPUB member retains Global Grey branding: {info.filename}")
        decoded_text = _text_member(info.filename, data[info.filename])
        if decoded_text is not None and BRANDING_TEXT.search(_decode_encodings(decoded_text)):
            raise ValueError(f"EPUB text member retains encoded Global Grey branding: {info.filename}")

    return {
        "package_document": package_path,
        "member_count": len(archive_names),
        "remaining_images": media,
        "removed_branding_members": sorted(REMOVED_MEMBERS - set(archive_names)),
        "scan": "ZIP names/comments/extra fields and all member bytes scanned; UTF-8 text decoded through HTML/XML entities and URL-percent encoding; only visually reviewed title image retained",
    }


def sanitize_epub(source: Path, destination: Path) -> dict:
    """Write a temporary sanitized EPUB while preserving its book text."""
    source_hash = sha256(source)
    if source_hash != EPUB_SHA256:
        raise ValueError(f"pinned raw EPUB SHA-256 mismatch: {source_hash}")
    infos, data, package_path, package = _read_epub(source)

    manifest = package.find("opf:manifest", NS)
    spine = package.find("opf:spine", NS)
    metadata = package.find("opf:metadata", NS)
    if manifest is None or spine is None or metadata is None:
        raise ValueError("EPUB package must contain metadata, manifest, and spine")

    removed_ids: set[str] = set()
    removed_paths = set(REMOVED_MEMBERS)
    for item in list(manifest.findall("opf:item", NS)):
        href = item.get("href")
        if href and _resolve_href(package_path, href) in removed_paths:
            if item.get("id"):
                removed_ids.add(item.attrib["id"])
            manifest.remove(item)
    for itemref in list(spine.findall("opf:itemref", NS)):
        if itemref.get("idref") in removed_ids:
            spine.remove(itemref)

    # Remove source-owned attribution/references from package metadata. The
    # user-facing README will retain the source link and attribution separately.
    for child in list(metadata):
        text = " ".join(child.itertext())
        if child.tag == f"{{{DC_NS}}}publisher" and BRANDING_TEXT.search(text):
            metadata.remove(child)
        elif child.tag == f"{{{DC_NS}}}description" and BRANDING_TEXT.search(text):
            metadata.remove(child)
        elif child.tag == f"{{{DC_NS}}}identifier" and BRANDING_TEXT.search(text):
            metadata.remove(child)
        elif child.tag == f"{{{OPF_NS}}}meta" and child.get("name") == "cover":
            metadata.remove(child)

    # Catch any unexpected Global Grey occurrence before writing. This is
    # deliberately fail-closed rather than attempting a fuzzy text rewrite.
    if BRANDING_TEXT.search(" ".join(package.itertext())):
        raise ValueError("unhandled Global Grey branding remains in EPUB package metadata")

    data[package_path] = ET.tostring(package, encoding="utf-8", xml_declaration=True)
    for name in REMOVED_MEMBERS:
        data.pop(name, None)

    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_destination = destination.with_name(f".{destination.name}.building")
    temp_destination.unlink(missing_ok=True)
    try:
        with ZipFile(temp_destination, "w") as output:
            output.comment = b""
            for info in infos:
                name = info.filename
                if name in REMOVED_MEMBERS:
                    continue
                payload = data[name]
                if name == "mimetype":
                    compression = ZIP_STORED
                else:
                    compression = info.compress_type if info.compress_type in (ZIP_STORED, ZIP_DEFLATED) else ZIP_DEFLATED
                out_info = ZipInfo(name, info.date_time)
                out_info.compress_type = compression
                out_info.external_attr = info.external_attr
                out_info.create_system = info.create_system
                out_info.flag_bits = 0
                out_info.comment = b""
                out_info.extra = b""
                output.writestr(out_info, payload)
        audit = audit_epub(temp_destination)
        os.replace(temp_destination, destination)
    finally:
        temp_destination.unlink(missing_ok=True)

    return {
        "raw_epub_sha256": source_hash,
        "candidate_epub_sha256": sha256(destination),
        "removed_members": sorted(name for name in REMOVED_MEMBERS if name in infos_by_name(infos)),
        "audit": audit,
    }


def infos_by_name(infos: list[ZipInfo]) -> set[str]:
    return {info.filename for info in infos}


def validate_derived_epub(pdf_path: Path, raw_epub: Path, candidate: Path) -> dict:
    """Prove a sanitized candidate equals both hash-pinned upstream sources."""
    raw_pdf_hash, raw_epub_hash = sha256(pdf_path), sha256(raw_epub)
    if raw_pdf_hash != PDF_SHA256 or raw_epub_hash != EPUB_SHA256:
        raise ValueError(f"raw source hash mismatch: PDF={raw_pdf_hash}, EPUB={raw_epub_hash}")
    with tempfile.TemporaryDirectory(prefix="oraculo-raw-compare-") as temp:
        baseline = compare(pdf_path, raw_epub, Path(temp) / "raw-report.json")
    if baseline["matches"] != 300 or not baseline["normalized_streams_equal"]:
        raise ValueError("raw PDF/EPUB baseline comparator did not pass all 300 records")

    audit = audit_epub(candidate)
    raw_entries = parse_epub(raw_epub)
    candidate_entries = parse_epub(candidate)
    pdf_entries, _, pdf_stream = parse_pdf(pdf_path)
    for entries, label in ((raw_entries, "raw EPUB"), (candidate_entries, "candidate EPUB"), (pdf_entries, "PDF")):
        validate_numbering(entries, label)
    if len(raw_entries) != 300 or len(candidate_entries) != 300 or len(pdf_entries) != 300:
        raise ValueError("raw EPUB, sanitized EPUB, and PDF must each contain 300 records")

    per_entry = []
    for raw, derived, pdf in zip(raw_entries, candidate_entries, pdf_entries):
        number = raw["number"]
        if derived["number"] != number or pdf["number"] != number:
            raise ValueError(f"numbering mismatch for maxim {number}")
        candidate_record = normalize(f'{number}. {derived["heading"]} {derived["body"]}')
        raw_record = normalize(f'{number}. {raw["heading"]} {raw["body"]}')
        pdf_record = normalize(f'{number}. {pdf["raw_record"]}')
        heading_match = normalize(derived["heading"]) == normalize(raw["heading"])
        body_match = normalize(derived["body"]) == normalize(raw["body"])
        epub_match = candidate_record == raw_record
        pdf_match = candidate_record == pdf_record
        if not epub_match or not pdf_match:
            raise ValueError(f"sanitized EPUB record {number} differs from a verified raw source")
        if not heading_match or not body_match:
            raise ValueError(f"sanitized EPUB heading or body {number} differs from raw EPUB")
        per_entry.append({
            "number": number,
            "candidate_heading_body_sha256": hashlib.sha256(candidate_record.encode("utf-8")).hexdigest(),
            "raw_epub_heading_match": heading_match,
            "raw_epub_body_match": body_match,
            "raw_epub_match": epub_match,
            "raw_pdf_match": pdf_match,
            "candidate_chars": len(candidate_record),
        })

    raw_stream = normalize(" ".join(f'{entry["number"]}. {entry["heading"]} {entry["body"]}' for entry in raw_entries))
    candidate_stream = normalize(" ".join(f'{entry["number"]}. {entry["heading"]} {entry["body"]}' for entry in candidate_entries))
    raw_pdf_stream = normalize(pdf_stream)
    streams_equal = raw_stream == candidate_stream == raw_pdf_stream
    if not streams_equal:
        raise ValueError("sanitized EPUB complete normalized stream differs from raw EPUB or PDF")

    return {
        "status": "passed",
        "raw_sources": {
            "pdf_url": PDF_URL,
            "pdf_sha256": raw_pdf_hash,
            "epub_url": EPUB_URL,
            "epub_sha256": raw_epub_hash,
            "baseline_record_matches": baseline["matches"],
            "baseline_pdf_stream_chars": baseline["pdf_stream_chars"],
            "baseline_epub_stream_chars": baseline["epub_stream_chars"],
            "baseline_streams_equal": baseline["normalized_streams_equal"],
        },
        "candidate": {
            "sha256": sha256(candidate),
            "records": len(candidate_entries),
            "stream_chars": len(candidate_stream),
            "matches_raw_epub": all(item["raw_epub_match"] for item in per_entry),
            "matches_raw_pdf": all(item["raw_pdf_match"] for item in per_entry),
            "matches_complete_stream": streams_equal,
        },
        "canonicalization": "NFC; NBSP to ASCII space; collapse ASCII space/tab/CR/LF/NBSP runs; trim record boundaries",
        "branding_audit": audit,
        "entries": per_entry,
    }


def _write_json_atomically(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _snapshot_file(path: Path) -> bytes | None:
    return path.read_bytes() if path.exists() else None


def _display_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def _restore_file(path: Path, previous: bytes | None) -> None:
    if previous is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.restore")
    try:
        temporary.write_bytes(previous)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def sanitize_and_publish(
    pdf_path: Path,
    raw_epub: Path,
    output: Path = DEFAULT_OUTPUT,
    raw_report: Path = DEFAULT_RAW_REPORT,
    derived_report: Path = DEFAULT_DERIVED_REPORT,
) -> dict:
    """Validate raw sources, prove a temporary candidate, then atomically publish it."""
    previous_output = _snapshot_file(output)
    previous_report = _snapshot_file(derived_report)
    base_report = {
        "status": "omitted",
        "source_urls": {"pdf": PDF_URL, "epub": EPUB_URL},
        "output": _display_path(output),
        "included": False,
    }
    try:
        raw_validation = compare(pdf_path, raw_epub, raw_report)
        base_report["raw_validation"] = {
            "pdf_sha256": raw_validation["sources"]["pdf_sha256"],
            "epub_sha256": raw_validation["sources"]["epub_sha256"],
            "record_matches": raw_validation["matches"],
            "pdf_stream_chars": raw_validation["pdf_stream_chars"],
            "epub_stream_chars": raw_validation["epub_stream_chars"],
            "streams_equal": raw_validation["normalized_streams_equal"],
        }
        with tempfile.TemporaryDirectory(prefix="oraculo-sanitized-epub-") as temp:
            candidate = Path(temp) / "candidate.epub"
            sanitized = sanitize_epub(raw_epub, candidate)
            proof = validate_derived_epub(pdf_path, raw_epub, candidate)
            success = {
                **base_report,
                "status": "passed",
                "included": True,
                "sanitization": sanitized,
                "semantic_proof": proof,
            }
            # Prepare the report before promoting the candidate. A failed
            # validation or report serialization never touches the final EPUB.
            report_temp = derived_report.with_name(f".{derived_report.name}.{os.getpid()}.tmp")
            try:
                report_temp.parent.mkdir(parents=True, exist_ok=True)
                report_temp.write_text(json.dumps(success, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                output.parent.mkdir(parents=True, exist_ok=True)
                staged_output = output.with_name(f".{output.name}.{os.getpid()}.ready")
                staged_output.unlink(missing_ok=True)
                try:
                    # Copy into the destination filesystem, then atomically
                    # replace the public path; /tmp may be another volume.
                    shutil.copyfile(candidate, staged_output)
                    try:
                        os.replace(staged_output, output)
                        os.replace(report_temp, derived_report)
                    except Exception:
                        # The EPUB and its proof report form one release unit.
                        # Roll back both paths if either atomic rename fails.
                        _restore_file(output, previous_output)
                        _restore_file(derived_report, previous_report)
                        raise
                finally:
                    staged_output.unlink(missing_ok=True)
            finally:
                report_temp.unlink(missing_ok=True)
        return success
    except (ValueError, OSError) as error:
        omitted = {**base_report, "reason": str(error)}
        if previous_output is not None:
            omitted["existing_output_preserved"] = True
            failure_report = derived_report.with_name(f"{derived_report.stem}-failed-attempt{derived_report.suffix}")
            omitted["failure_report"] = str(failure_report)
            _write_json_atomically(failure_report, omitted)
        else:
            _write_json_atomically(derived_report, omitted)
        return omitted


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, help="Pinned original PDF (downloaded to temp if omitted)")
    parser.add_argument("--epub", type=Path, help="Pinned original EPUB (downloaded to temp if omitted)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--raw-report", type=Path, default=DEFAULT_RAW_REPORT)
    parser.add_argument("--report", type=Path, default=DEFAULT_DERIVED_REPORT)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="oraculo-source-inputs-") as temp:
        temp_dir = Path(temp)
        pdf = args.pdf or temp_dir / "source.pdf"
        epub = args.epub or temp_dir / "source.epub"
        if args.pdf is None:
            urlretrieve(PDF_URL, pdf)
        if args.epub is None:
            urlretrieve(EPUB_URL, epub)
        result = sanitize_and_publish(pdf, epub, args.output, args.raw_report, args.report)
    if result["included"]:
        print(f"Sanitized EPUB included: {args.output} (300/300 exact records)")
        return 0
    print(f"Sanitized EPUB omitted (fail-closed): {result['reason']}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
