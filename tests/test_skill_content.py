from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from urllib.request import urlretrieve
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.extract_validate import (  # noqa: E402
    EPUB_SHA256,
    EPUB_URL,
    PDF_SHA256,
    PDF_URL,
    Paragraphs,
    normalize,
    parse_epub,
    sha256,
)
from scripts.generate_skill_data import (  # noqa: E402
    ALLOWED_CUES,
    CONTEXT_CUES,
    INDEX_END,
    INDEX_START,
    SKILL as DEFAULT_SKILL,
    TOPICS_END,
    TOPICS_START,
    cue,
    generate,
    validate_context_cues,
)


@pytest.fixture(scope="session")
def source_epub(tmp_path_factory: pytest.TempPathFactory) -> Path:
    source = (
        Path(os.environ["ORACULO_EPUB"])
        if os.environ.get("ORACULO_EPUB")
        else tmp_path_factory.mktemp("pinned-epub") / "source.epub"
    )
    if not os.environ.get("ORACULO_EPUB"):
        urlretrieve(EPUB_URL, source)
    assert sha256(source) == EPUB_SHA256
    return source


@pytest.fixture(scope="session")
def source_pdf(tmp_path_factory: pytest.TempPathFactory) -> Path:
    source = (
        Path(os.environ["ORACULO_PDF"])
        if os.environ.get("ORACULO_PDF")
        else tmp_path_factory.mktemp("pinned-pdf") / "source.pdf"
    )
    if not os.environ.get("ORACULO_PDF"):
        urlretrieve(PDF_URL, source)
    assert sha256(source) == PDF_SHA256
    return source


def _snapshot(directory: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


def _index_lines(content: str) -> list[str]:
    start = content.index(INDEX_START) + len(INDEX_START)
    end = content.index(INDEX_END, start)
    lines = content[start:end].strip().splitlines()
    assert lines[0] == "## Maxim Index"
    return lines[2:]


def _maxim_records(path: Path) -> list[tuple[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 899  # 600 source lines plus 299 separators
    records = []
    for index in range(300):
        start = index * 3
        heading, body = lines[start:start + 2]
        assert heading and body
        records.append((heading, body))
        if index < 299:
            assert lines[start + 2] == ""
    return records


def _expected_topic_lines() -> list[str]:
    grouped: dict[str, list[int]] = defaultdict(list)
    for number, topic in CONTEXT_CUES.items():
        grouped[topic].append(int(number))
    return [f"{topic}: {', '.join(map(str, numbers))}" for topic, numbers in grouped.items()]


def test_skill_data_matches_pinned_epub_source(source_epub: Path) -> None:
    entries = parse_epub(source_epub)
    records = _maxim_records(DEFAULT_SKILL / "maxims.txt")
    assert len(entries) == 300
    for i, entry in enumerate(entries):
        heading, body = records[i]
        assert heading == f'{entry["number"]}. {entry["heading"]}'
        assert body == entry["body"]
        assert "\n" not in body and "\r" not in body


def test_maxim_216_preserves_both_source_paragraphs(source_epub: Path) -> None:
    parser = Paragraphs()
    with ZipFile(source_epub) as archive:
        parser.feed(archive.read("index_split_005.html").decode("utf-8"))
    paragraphs = [normalize(value) for value in parser.paragraphs]
    start = next(index for index, value in enumerate(paragraphs) if value.startswith("216."))
    assert paragraphs[start] == "216. Be Expressive."
    body_paragraphs = []
    for value in paragraphs[start + 1:]:
        if re.match(r"^\d{1,3}\.\s+", value):
            break
        if value and value != "THE END":
            body_paragraphs.append(value)
    assert len(body_paragraphs) == 2
    stored = _maxim_records(DEFAULT_SKILL / "maxims.txt")
    assert stored[216 - 1][1] == " ".join(body_paragraphs)


def test_in_skill_index_is_exactly_300_title_only_records() -> None:
    content = (DEFAULT_SKILL / "SKILL.md").read_text(encoding="utf-8")
    index = _index_lines(content)
    maxims = _maxim_records(DEFAULT_SKILL / "maxims.txt")
    bodies = {body for _, body in maxims}
    assert len(index) == 300
    numbers = []
    for i, line in enumerate(index, 1):
        match = re.fullmatch(r"(\d+)\. (.+)", line)
        assert match
        number, title = match.groups()
        numbers.append(int(number))
        assert int(number) == i
        assert title == maxims[i - 1][0].split(". ", 1)[1]
        assert line not in bodies
    assert numbers == list(range(1, 301)) and len(set(numbers)) == 300


def test_topics_metadata_matches_canonical_assignments_and_is_ordered() -> None:
    content = (DEFAULT_SKILL / "SKILL.md").read_text(encoding="utf-8")
    frontmatter = content.split("---\n", 2)[1]
    fields = [
        "  full_title:", "  alternative_title:", "  author:",
        "  topics: |", "  first_published:",
    ]
    positions = [frontmatter.index(field) for field in fields]
    assert positions == sorted(positions)
    match = re.search(r"^  topics: \|\n(?P<value>(?:    .+\n)+)", frontmatter, flags=re.MULTILINE)
    assert match
    topics = [line[4:] for line in match.group("value").splitlines()]
    assert topics == _expected_topic_lines()
    assert all(not re.search(r'"|\'', line) for line in topics)
    assert set(CONTEXT_CUES) == {str(number) for number in range(1, 301)}
    assert set(CONTEXT_CUES.values()) <= ALLOWED_CUES
    assert len([item for line in topics for item in line.split(": ", 1)[1].split(", ")]) == 300
    assert "Fortune, success, and adversity: 1, 6, 21, 38, 61, 102, 139, 196, 199, 242, 281, 285" in topics


def test_cues_are_explicit_numbered_assignments() -> None:
    validate_context_cues()
    assert cue({"number": 46, "heading": "Master your Antipathies", "body": ""}) == "Self-command and personal conduct"
    with pytest.raises(KeyError):
        cue({"heading": "No number", "body": ""})


def test_rg_number_and_exact_title_return_two_line_record() -> None:
    records = _maxim_records(DEFAULT_SKILL / "maxims.txt")
    for number in (1, 42, 216, 300):
        header, body = records[number - 1]
        exact_title = header.split(". ", 1)[1]
        for pattern in (rf"^{number}\.", rf"^\d+\. {re.escape(exact_title)}"):
            output = subprocess.run(
                ["rg", "-n", "-A1", pattern, str(DEFAULT_SKILL / "maxims.txt")],
                check=True,
                text=True,
                capture_output=True,
            ).stdout.splitlines()
            assert len(output) == 2
            assert output[0].endswith(header)
            assert output[1].endswith(body)


def test_rg_topic_number_alternation_returns_selected_two_line_records() -> None:
    numbers = (1, 6, 21, 38, 61, 102, 139, 196, 199, 242, 281, 285)
    pattern = r"^(1|6|21|38|61|102|139|196|199|242|281|285)\."
    output = subprocess.run(
        ["rg", "-n", "-A1", pattern, str(DEFAULT_SKILL / "maxims.txt")],
        check=True,
        text=True,
        capture_output=True,
    ).stdout.splitlines()
    groups: list[list[str]] = [[]]
    for line in output:
        if line == "--":
            groups.append([])
        else:
            groups[-1].append(line)
    records = _maxim_records(DEFAULT_SKILL / "maxims.txt")
    assert len(groups) == len(numbers)
    for group, number in zip(groups, numbers):
        assert len(group) == 2
        assert group[0].endswith(records[number - 1][0])
        assert group[1].endswith(records[number - 1][1])


def test_skill_frontmatter_ui_name_instructions_and_package_boundary() -> None:
    content = (DEFAULT_SKILL / "SKILL.md").read_text(encoding="utf-8")
    ui = (DEFAULT_SKILL / "agents" / "openai.yaml").read_text(encoding="utf-8")
    assert content.startswith("---\nname: oraculo-manual\n")
    description = content.split("description:", 1)[1].splitlines()[0]
    assert "Baltasar Gracián" in description
    assert "1647" in description and "Joseph Jacobs" in description and "1892" in description
    assert "# Oráculo Manual" in content
    assert 'display_name: "Oráculo Manual"' in ui
    assert "index.md" not in content and "maxims.md" not in content
    assert "maxims.txt" in content and "rg -n -A1" in content
    assert r"^\d+\. Born to Command\." in content
    assert r"^(1|6|21|38|61|102|139|196|199|242|281|285)\." in content
    assert "blank separator line between adjacent records" in content
    assert "topics metadata" in content
    assert not list(DEFAULT_SKILL.rglob("*.pdf"))
    assert not list(DEFAULT_SKILL.rglob("*.epub"))
    assert not (DEFAULT_SKILL / "index.md").exists()
    assert not (DEFAULT_SKILL / "maxims.md").exists()


def test_generator_refuses_to_write_without_pdf_comparison(source_epub: Path) -> None:
    before = _snapshot(DEFAULT_SKILL)
    with pytest.raises(ValueError, match="PDF input is required"):
        generate(source_epub)
    assert _snapshot(DEFAULT_SKILL) == before


def test_generator_refuses_hash_mismatch_without_writing(tmp_path: Path) -> None:
    epub = tmp_path / "wrong.epub"
    epub.write_bytes(b"not the pinned EPUB")
    before = _snapshot(DEFAULT_SKILL)
    with pytest.raises(ValueError, match="Pinned EPUB SHA-256 mismatch"):
        generate(epub, tmp_path / "source.pdf")
    assert _snapshot(DEFAULT_SKILL) == before


def test_generator_refuses_pdf_hash_mismatch_without_writing(
    tmp_path: Path, source_epub: Path,
) -> None:
    pdf = tmp_path / "wrong.pdf"
    pdf.write_bytes(b"not the pinned PDF")
    before = _snapshot(DEFAULT_SKILL)
    with pytest.raises(ValueError, match="source hash mismatch"):
        generate(source_epub, pdf)
    assert _snapshot(DEFAULT_SKILL) == before


def test_generator_refuses_comparator_mismatch_without_writing(
    tmp_path: Path, source_epub: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.generate_skill_data as generator

    monkeypatch.setattr(generator, "compare", lambda *args: {
        "matches": 299, "normalized_streams_equal": False,
    })
    before = _snapshot(DEFAULT_SKILL)
    with pytest.raises(ValueError, match="PDF/EPUB comparator did not pass all 300 records"):
        generate(source_epub, tmp_path / "source.pdf")
    assert _snapshot(DEFAULT_SKILL) == before


def test_generator_requires_template_markers_before_writing(
    tmp_path: Path, source_epub: Path, source_pdf: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.generate_skill_data as generator

    destination = tmp_path / "skill"
    destination.mkdir()
    (destination / "SKILL.md").write_text("no generated markers\n", encoding="utf-8")
    monkeypatch.setattr(generator, "SKILL", destination)
    before = _snapshot(destination)
    with pytest.raises(ValueError, match="must contain exactly one"):
        generate(source_epub, source_pdf)
    assert _snapshot(destination) == before


def test_generator_success_writes_one_exact_data_file_and_in_skill_index(
    tmp_path: Path, source_epub: Path, source_pdf: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.generate_skill_data as generator

    destination = tmp_path / "skill"
    destination.mkdir()
    shutil.copy2(DEFAULT_SKILL / "SKILL.md", destination / "SKILL.md")
    (destination / "index.md").write_text("obsolete index", encoding="utf-8")
    (destination / "maxims.md").write_text("obsolete records", encoding="utf-8")
    monkeypatch.setattr(generator, "SKILL", destination)

    generate(source_epub, source_pdf)

    entries = parse_epub(source_epub)
    records = _maxim_records(destination / "maxims.txt")
    for index, entry in enumerate(entries):
        assert records[index] == (f'{entry["number"]}. {entry["heading"]}', entry["body"])
    content = (destination / "SKILL.md").read_text(encoding="utf-8")
    assert _index_lines(content) == [
        f'{entry["number"]}. {entry["heading"]}' for entry in entries
    ]
    assert "  topics: |\n" in content
    for topic_line in _expected_topic_lines():
        assert f"    {topic_line}\n" in content
    assert not (destination / "index.md").exists()
    assert not (destination / "maxims.md").exists()
    assert stat.S_IMODE((destination / "SKILL.md").stat().st_mode) == 0o644
    assert stat.S_IMODE((destination / "maxims.txt").stat().st_mode) == 0o644


def test_generator_rolls_back_both_outputs_when_second_promotion_fails(
    tmp_path: Path, source_epub: Path, source_pdf: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import scripts.generate_skill_data as generator

    destination = tmp_path / "skill"
    destination.mkdir()
    skill_path = destination / "SKILL.md"
    maxims_path = destination / "maxims.txt"
    skill_path.write_bytes((DEFAULT_SKILL / "SKILL.md").read_bytes() + b"\n# previous skill bytes\n")
    skill_path.chmod(0o640)
    maxims_path.write_bytes(b"previous maxims bytes\n")
    previous = {skill_path: skill_path.read_bytes(), maxims_path: maxims_path.read_bytes()}
    previous_skill_mode = stat.S_IMODE(skill_path.stat().st_mode)
    monkeypatch.setattr(generator, "SKILL", destination)
    replace = generator.os.replace
    calls = 0

    def fail_second_replace(source: str | os.PathLike[str], target: str | os.PathLike[str]) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("injected second promotion failure")
        replace(source, target)

    monkeypatch.setattr(generator.os, "replace", fail_second_replace)
    with pytest.raises(OSError, match="injected second promotion failure"):
        generate(source_epub, source_pdf)

    assert {path: path.read_bytes() for path in previous} == previous
    assert stat.S_IMODE(skill_path.stat().st_mode) == previous_skill_mode
    assert sorted(path.name for path in destination.glob(".*.tmp")) == []
