# Source and derivative

This repository's text is checked against the Global Grey editions of Baltasar
Gracián's *The Art of Worldly Wisdom*, translated by Joseph Jacobs (1892):

- [Global Grey book card](https://www.globalgreyebooks.com/art-of-worldly-wisdom-ebook.html)
- [PDF source](https://www.globalgreyebooks.com/ebooks/baltasar-gracian_art-of-worldly-wisdom.pdf)
- [EPUB source](https://www.globalgreyebooks.com/ebooks/baltasar-gracian_art-of-worldly-wisdom.epub)

The upstream binary inputs are downloaded to temporary storage and are not
redistributed here. Their expected SHA-256 digests are pinned in
`scripts/extract_validate.py`. The EPUB provides semantic paragraph boundaries;
PDF extracted text provides an independent complete-text cross-check. The
validator retains a per-entry JSON report and fails on source hash drift or any
heading/body mismatch. Canonicalization is NFC plus collapse of ASCII spaces,
tabs, CR/LF and NBSP runs, with record-boundary trimming only. Separately, PDF
extraction reconstructs physical line wraps: a newline after a lexical hyphen
is joined to a lowercase continuation, retaining the hyphen. This layout
reconstruction does not alter canonicalization. The report lists each EPUB
heading/body paragraph location and maps each PDF heading offset to its exact
source page using cumulative normalized page offsets. PDF-only exclusions and
line-wrap handling are explicit in the validator.

`art-of-worldly-wisdom-joseph-jacobs-1892.pdf` is a disclosed derivative, not an
unmodified upstream file. It was generated from the pinned Global Grey PDF with
`scripts/sanitize_pdf.py`, omitting source pages 1 and 3, removing Global Grey
URI annotations from retained pages, and clearing document/XMP metadata. All
other source pages are retained in order.

The sanitized derivative is checked page-by-page for visible extracted text
containing `Global Grey` or `globalgreyebooks`; the sanitizer regression test
also verifies all retained pages' text against the source. A manual rendered
inspection of the first retained title page found only the book title and
author. Its raster image is the only embedded image on that page.

Reproduce source validation with Python 3.13, pdfplumber 0.11.11,
pdfminer.six 20260107, and pypdf 7.3.0:

```sh
uv tool run --isolated --python 3.13 \
  --with 'pdfplumber==0.11.11' --with 'pdfminer.six==20260107' \
  --with 'pypdf==7.3.0' python scripts/extract_validate.py \
  --report /tmp/oraculo-source-validation-report.json
```

The validator always compares the pinned sources and writes its JSON report.
The default report path is `docs/source-validation-report.json`; provide
`--report /tmp/...` to run in a read-only checkout without changing tracked
files. `--check` is not a separate read-only mode.

Run the focused checks with either pytest entry point:

```sh
uv tool run --isolated --python 3.13 \
  --with 'pdfplumber==0.11.11' --with 'pdfminer.six==20260107' \
  --with 'pypdf==7.3.0' --with 'pytest' pytest -q tests/test_source_validation.py
uv tool run --isolated --python 3.13 \
  --with 'pdfplumber==0.11.11' --with 'pdfminer.six==20260107' \
  --with 'pypdf==7.3.0' --with 'pytest' python -m pytest -q tests/test_source_validation.py
```

On a clean checkout the focused tests download the pinned PDF and EPUB into a
temporary pytest directory; the validator checks their SHA-256 values before
parsing. To reuse local source copies instead, set `ORACULO_PDF=/path/to/source.pdf`
and/or `ORACULO_EPUB=/path/to/source.epub`. The test asserts both all 300 record
pairs and complete normalized-stream equality; equal entry pairs alone do not
allow a stream mismatch to pass.

To provide already-downloaded files, pass `--pdf PATH --epub PATH`; hashes are
still verified before parsing. For example, with downloaded inputs:

```sh
uv tool run --isolated --python 3.13 \
  --with 'pdfplumber==0.11.11' --with 'pdfminer.six==20260107' \
  --with 'pypdf==7.3.0' python scripts/extract_validate.py \
  --pdf /path/to/source.pdf --epub /path/to/source.epub \
  --report /tmp/oraculo-source-validation-report.json
```
