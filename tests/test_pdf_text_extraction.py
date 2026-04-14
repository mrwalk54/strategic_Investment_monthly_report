"""PDF 提取：文字层与 OCR 回退（与 interview_ai_windows_helper 行为对齐）。"""

from pathlib import Path
from unittest.mock import patch

import pytest

from app.services import document_text_extraction as dte
from app.services.document_text_extraction import extract_text_from_file


def test_extract_pdf_with_text_layer_via_pypdf(tmp_path: Path):
    fitz = pytest.importorskip("fitz")
    path = tmp_path / "with_text.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "strategic_report_test_body " * 5)
    doc.save(str(path))
    doc.close()

    text = extract_text_from_file(path)
    assert "strategic_report_test_body" in text


def test_extract_pdf_triggers_ocr_when_text_layer_too_short(tmp_path: Path):
    path = tmp_path / "short.pdf"
    path.write_bytes(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")

    with (
        patch.object(dte, "_extract_pdf_pypdf", return_value=""),
        patch.object(dte, "_extract_pdf_pymupdf_text", return_value=""),
        patch.object(dte, "_extract_pdf_ocr", return_value="OCR识别结果"),
    ):
        out = extract_text_from_file(path)
    assert out == "OCR识别结果"
