from __future__ import annotations

import re
import os
import subprocess
import sys
from urllib.request import urlretrieve

import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.extract_validate import EPUB_SHA256, EPUB_URL, parse_epub, sha256
from scripts.generate_skill_data import ALLOWED_CUES, CONTEXT_CUES, cue, generate, validate_context_cues

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "oraculo-manual"


@pytest.fixture(scope="session")
def source_epub(tmp_path_factory: pytest.TempPathFactory) -> Path:
    source = Path(os.environ["ORACULO_EPUB"]) if os.environ.get("ORACULO_EPUB") else tmp_path_factory.mktemp("pinned-epub") / "source.epub"
    if not os.environ.get("ORACULO_EPUB"):
        urlretrieve(EPUB_URL, source)
    assert sha256(source) == EPUB_SHA256
    return source


def test_skill_data_matches_pinned_epub_source(source_epub: Path) -> None:
    entries = parse_epub(source_epub)
    lines = (SKILL / 'maxims.md').read_text(encoding='utf-8').splitlines()
    assert len(entries) == 300
    assert len(lines) == 600
    for i, entry in enumerate(entries):
        assert lines[2*i] == f'{entry["number"]}. {entry["heading"]}'
        assert lines[2*i+1] == entry['body']
        assert '\n' not in lines[2*i+1]


def test_index_coverage_titles_cues_and_no_bodies() -> None:
    lines = (SKILL / 'index.md').read_text(encoding='utf-8').splitlines()[4:]
    assert len(lines) == 300
    numbers = []
    maxims = (SKILL / 'maxims.md').read_text(encoding='utf-8').splitlines()
    full_bodies = set(maxims[1::2])
    for i, line in enumerate(lines, 1):
        match = re.fullmatch(r'(\d+)\. \*\*(.+)\*\* — (.+)', line)
        assert match
        number, title, context = match.groups()
        numbers.append(int(number))
        assert context == CONTEXT_CUES[number]
        assert title == maxims[(i-1)*2].split('. ', 1)[1]
        assert 1 <= len(context.split()) <= 12
        assert not re.search(r'[\u0400-\u04ff]', line)
        assert line not in full_bodies
    assert numbers == list(range(1, 301)) and len(set(numbers)) == 300
    assert set(CONTEXT_CUES) == {str(number) for number in range(1, 301)}
    assert set(CONTEXT_CUES.values()) <= ALLOWED_CUES
    assert "Judgment, learning, and discernment" in lines[1]
    assert "Effective action and execution" in lines[12]
    assert "Effective action and execution" in lines[16]
    assert CONTEXT_CUES["46"] == "Self-command and personal conduct"
    assert CONTEXT_CUES["300"] == "Character, conduct, and values"
    assert CONTEXT_CUES["2"] == "Judgment, learning, and discernment"
    assert CONTEXT_CUES["13"] == CONTEXT_CUES["17"] == "Effective action and execution"
    assert CONTEXT_CUES["50"] == "Self-command and personal conduct"
    assert CONTEXT_CUES["133"] == "Social relations and community"
    assert CONTEXT_CUES["85"] == "Appearance and public perception"
    assert CONTEXT_CUES["90"] == "Character, conduct, and values"
    assert CONTEXT_CUES["232"] == "Practical judgment in everyday affairs"
    assert CONTEXT_CUES["282"] == "Reputation and public standing"
    assert CONTEXT_CUES["298"] == "Judgment, learning, and discernment"


def test_cues_are_explicit_numbered_assignments() -> None:
    assert cue({"number": 46, "heading": "Master your Antipathies", "body": ""}) == "Self-command and personal conduct"
    with pytest.raises(KeyError):
        cue({"heading": "No number", "body": ""})


def test_rg_number_and_exact_title_return_two_line_record() -> None:
    lines = (SKILL / 'maxims.md').read_text(encoding='utf-8').splitlines()
    for number in (1, 42, 216, 300):
        header = lines[2*(number-1)]
        for pattern in (rf'^{number}\.', '^' + re.escape(header)):
            output = subprocess.run(['rg', '-n', '-A1', pattern, str(SKILL/'maxims.md')],
                                    check=True, text=True, capture_output=True).stdout.splitlines()
            assert len(output) == 2
            assert output[0].endswith(header)
            assert output[1].endswith(lines[2*(number-1)+1])


def test_skill_has_frontmatter_guidance_and_no_pdf() -> None:
    content = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
    assert content.startswith('---\nname: oraculo-manual\n')
    assert 'index.md' in content and 'maxims.md' in content and 'rg -n -A1' in content
    assert not list(SKILL.rglob('*.pdf'))


def test_generator_refuses_to_write_without_pdf_comparison(source_epub: Path) -> None:
    before = {path.name: path.read_bytes() for path in SKILL.iterdir() if path.is_file()}
    with pytest.raises(ValueError, match="PDF input is required"):
        generate(source_epub)
    after = {path.name: path.read_bytes() for path in SKILL.iterdir() if path.is_file()}
    assert after == before


def test_generator_refuses_hash_mismatch_without_writing(tmp_path: Path) -> None:
    epub = tmp_path / "wrong.epub"
    epub.write_bytes(b"not the pinned EPUB")
    before = {path.name: path.read_bytes() for path in SKILL.iterdir() if path.is_file()}
    with pytest.raises(ValueError, match="Pinned EPUB SHA-256 mismatch"):
        generate(epub, tmp_path / "source.pdf")
    after = {path.name: path.read_bytes() for path in SKILL.iterdir() if path.is_file()}
    assert after == before


def test_generator_refuses_pdf_hash_mismatch_without_writing(
    tmp_path: Path, source_epub: Path,
) -> None:
    pdf = tmp_path / "wrong.pdf"
    pdf.write_bytes(b"not the pinned PDF")
    before = {path.name: path.read_bytes() for path in SKILL.iterdir() if path.is_file()}
    with pytest.raises(ValueError, match="source hash mismatch"):
        generate(source_epub, pdf)
    after = {path.name: path.read_bytes() for path in SKILL.iterdir() if path.is_file()}
    assert after == before


def test_generator_refuses_comparator_mismatch_without_writing(
    tmp_path: Path, source_epub: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.generate_skill_data as generator

    monkeypatch.setattr(generator, "compare", lambda *args: {
        "matches": 299, "normalized_streams_equal": False,
    })
    before = {path.name: path.read_bytes() for path in SKILL.iterdir() if path.is_file()}
    with pytest.raises(ValueError, match="PDF/EPUB comparator did not pass all 300 records"):
        generate(source_epub, tmp_path / "source.pdf")
    after = {path.name: path.read_bytes() for path in SKILL.iterdir() if path.is_file()}
    assert after == before
