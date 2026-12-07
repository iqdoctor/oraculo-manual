#!/usr/bin/env python3
"""Create the disclosed, branding-free derivative of the Global Grey PDF."""
from __future__ import annotations

import argparse
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, NameObject


def sanitize(source: Path, destination: Path) -> None:
    reader = PdfReader(source)
    writer = PdfWriter()
    removed_pages = {0, 2}  # branded cover and publisher/website page
    retained = []
    for index, page in enumerate(reader.pages):
        if index in removed_pages:
            continue
        annotations = page.get("/Annots", [])
        kept = []
        for annotation_ref in annotations:
            annotation = annotation_ref.get_object()
            action = annotation.get("/A")
            uri = str(action.get("/URI", "")) if action else ""
            if action and "/URI" in action and "globalgreyebooks.com" in uri.lower():
                continue
            kept.append(annotation_ref)
        if annotations:
            page[NameObject("/Annots")] = ArrayObject(kept)
        writer.add_page(page)
        retained.append(index + 1)
    writer.add_metadata({})
    root = writer._root_object
    if "/Metadata" in root:
        del root["/Metadata"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("wb") as stream:
        writer.write(stream)
    if len(retained) != 67 or len(PdfReader(destination).pages) != 67:
        raise ValueError("sanitized derivative must retain 67 source pages")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    sanitize(args.source, args.destination)
    print(f"Wrote 67-page branding-free derivative: {args.destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
