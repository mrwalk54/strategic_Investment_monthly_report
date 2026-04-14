from pathlib import Path

from app.services.document_text_extraction import combine_attachment_texts, extract_text_from_file


def test_extract_text_from_txt_utf8(tmp_path: Path):
    p = tmp_path / "a.txt"
    p.write_text("hello 中文", encoding="utf-8")
    assert "中文" in extract_text_from_file(p)


def test_combine_attachment_texts_joins_sections(tmp_path: Path):
    p1 = tmp_path / "a.txt"
    p1.write_text("AAA", encoding="utf-8")
    p2 = tmp_path / "b.txt"
    p2.write_text("BBB", encoding="utf-8")
    out = combine_attachment_texts([p1, p2])
    assert "AAA" in out and "BBB" in out
