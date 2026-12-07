from __future__ import annotations

import re
import os
import subprocess
import sys
from urllib.request import urlretrieve

import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.extract_validate import EPUB_SHA256, parse_epub, sha256
from scripts.generate_skill_data import generate

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "oraculo-manual"


@pytest.fixture(scope="session")
def source_epub(tmp_path_factory: pytest.TempPathFactory) -> Path:
    source = Path(os.environ["ORACULO_EPUB"]) if os.environ.get("ORACULO_EPUB") else tmp_path_factory.mktemp("pinned-epub") / "source.epub"
    if not os.environ.get("ORACULO_EPUB"):
        urlretrieve("https://www.globalgreyebooks.com/ebooks/baltasar-gracian_art-of-worldly-wisdom.epub", source)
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
        assert title == maxims[(i-1)*2].split('. ', 1)[1]
        assert 1 <= len(context.split()) <= 12
        assert not re.search(r'[\u0400-\u04ff]', line)
        assert line not in full_bodies
    assert numbers == list(range(1, 301)) and len(set(numbers)) == 300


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
