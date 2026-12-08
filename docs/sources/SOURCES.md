# Source text and public derivatives

This repository's 300 English maxim records are checked against the Global Grey editions of Baltasar Gracián's *The Art of Worldly Wisdom*, translated by Joseph Jacobs (1892):

- [Global Grey book card](https://www.globalgreyebooks.com/art-of-worldly-wisdom-ebook.html)
- [PDF source](https://www.globalgreyebooks.com/ebooks/baltasar-gracian_art-of-worldly-wisdom.pdf)
- [EPUB source](https://www.globalgreyebooks.com/ebooks/baltasar-gracian_art-of-worldly-wisdom.epub)

The branded PDF and EPUB are downloaded only to temporary storage and are not redistributed. Their SHA-256 digests are pinned in `scripts/extract_validate.py`. The EPUB provides semantic paragraph boundaries; PDF extracted text is an independent full-text cross-check. The unchanged raw comparator fails on source-hash drift, numbering/content mismatch, or any heading/body or normalized-stream difference. It checks all 300 records and the complete 195,304-character streams. Canonicalization is NFC plus collapsing ASCII spaces, tabs, CR/LF, and NBSP runs to one ASCII space, with record-boundary trimming only. PDF reconstruction joins a physical line-wrap hyphen before a lowercase continuation and retains the hyphen. Explicit PDF-only exclusions are recorded in the raw validation report.

`source-validation-report.json` records the raw PDF↔EPUB source comparison. Reproduce it with Python 3.13, pdfplumber 0.11.11, pdfminer.six 20260107, and pypdf 7.3.0:

```sh
uv tool run --isolated --python 3.13 \
  --with 'pdfplumber==0.11.11' --with 'pdfminer.six==20260107' \
  --with 'pypdf==7.3.0' python scripts/extract_validate.py \
  --report /tmp/oraculo-source-validation-report.json
```

The validator downloads the originals to temporary storage when `--pdf` and `--epub` are not supplied. It always verifies both pinned hashes before parsing. The default tracked raw report is `docs/sources/source-validation-report.json`; provide a temporary `--report` path for a read-only checkout. To use explicit local input paths, pass `--pdf PATH --epub PATH`; source hashes remain mandatory.

## Branding-free derivatives

`art-of-worldly-wisdom-joseph-jacobs-1892.pdf` is a disclosed derivative, not an unmodified upstream file. It was generated from the pinned Global Grey PDF with `scripts/sanitize_pdf.py`, omitting source pages 1 and 3, removing Global Grey URI annotations from retained pages, and clearing document/XMP metadata. All other source pages are retained in order; regression tests verify text preservation and the absence of Global Grey visible text, links, or metadata.

The optional `art-of-worldly-wisdom-joseph-jacobs-1892.epub` is included only when `sanitized-epub-validation-report.json` records a successful debranding and exact-text proof. The sanitizer removes the branded cover and publisher page/logo, strips Global Grey publisher/description/source URL metadata, and retains only a visually reviewed title-and-author image. It scans archive paths, ZIP comments/extra fields, member bytes, UTF-8 text after HTML/XML entity and URL-percent decoding, and allowlisted media hashes. It then verifies all 300 candidate headings and bodies and the complete normalized stream against both hash-verified originals. The sanitized EPUB is a derivative with its own SHA-256, never passed through the raw-hash gate as though it were the original. If any branding cannot be proven absent or any content differs, the EPUB is omitted and the report records the fail-closed reason; exact text is never relaxed.

The sanitized PDF and optional EPUB are documentation/source artifacts under `docs/sources/`; neither belongs in `skills/oraculo-manual` or the installed skill.

Run the focused checks:

```sh
uv tool run --isolated --python 3.13 \
  --with 'pdfplumber==0.11.11' --with 'pdfminer.six==20260107' \
  --with 'pypdf==7.3.0' --with 'pytest' python -m pytest -q tests/test_source_validation.py tests/test_epub_sanitization.py
```

On a clean checkout the source tests download pinned originals into a temporary pytest directory. Set `ORACULO_PDF=/path/to/source.pdf` and/or `ORACULO_EPUB=/path/to/source.epub` to reuse local comparison inputs.
