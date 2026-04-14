from __future__ import annotations

import io
from pathlib import Path

# 与 interview_ai_windows_helper/src/storage/resume_ingest.py 对齐：少于此字数视为无文字层，继续 PyMuPDF / OCR
_MIN_PDF_TEXT_CHARS = 40


def extract_text_from_file(path: Path) -> str:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"文件不存在：{path}")
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return _read_txt(path)
    if suffix == ".pdf":
        return _read_pdf(path)
    if suffix == ".docx":
        return _read_docx(path)
    if suffix == ".doc":
        raise ValueError("暂不支持旧版 .doc，请在 Word 中另存为 .docx 后上传。")
    raise ValueError(f"不支持的文件类型：{suffix}")


def combine_attachment_texts(paths: list[Path], max_total_chars: int = 120_000) -> str:
    parts: list[str] = []
    for p in paths:
        p = Path(p)
        try:
            text = extract_text_from_file(p).strip()
        except Exception as exc:
            parts.append(f"=== 文件：{p.name} ===\n[无法提取正文：{exc}]")
            continue
        if not text:
            parts.append(f"=== 文件：{p.name} ===\n[正文为空]")
        else:
            parts.append(f"=== 文件：{p.name} ===\n{text}")
    combined = "\n\n".join(parts)
    if len(combined) > max_total_chars:
        return combined[:max_total_chars] + "\n\n[内容过长已截断，仅保留前段用于推测。]"
    return combined


def _read_txt(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _extract_pdf_pypdf(file_path: str) -> str:
    from pypdf import PdfReader

    reader = PdfReader(file_path)
    parts: list[str] = []
    for page in reader.pages:
        t = page.extract_text()
        if t:
            parts.append(t)
    return "\n\n".join(parts).strip()


def _extract_pdf_pymupdf_text(file_path: str) -> str:
    import fitz

    doc = fitz.open(file_path)
    try:
        parts: list[str] = []
        for i in range(doc.page_count):
            t = doc[i].get_text()
            if t:
                parts.append(t.strip())
        return "\n\n".join(parts).strip()
    finally:
        doc.close()


def _extract_pdf_ocr(file_path: str) -> str:
    """对扫描件/纯图片 PDF：渲染页面为位图后 OCR（中英文）。逻辑参考 interview_ai_windows_helper resume_ingest。"""
    import numpy as np
    from PIL import Image

    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("请安装 PyMuPDF 以支持扫描版 PDF：pip install PyMuPDF") from exc
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        raise RuntimeError(
            "扫描版/图片型 PDF 需要 OCR，请安装：pip install rapidocr-onnxruntime"
        ) from exc

    engine = RapidOCR()
    doc = fitz.open(file_path)
    parts: list[str] = []
    try:
        for i in range(doc.page_count):
            page = doc[i]
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            arr = np.array(img.convert("RGB"))
            result, _ = engine(arr)
            if result:
                lines = [line[1] for line in result if line[1]]
                parts.append("\n".join(lines))
    finally:
        doc.close()
    return "\n\n".join(parts).strip()


def _extract_pdf(file_path: str) -> str:
    """PDF：先数字文字层（pypdf → PyMuPDF），仍过少则用 OCR。"""
    text = _extract_pdf_pypdf(file_path)
    if len(text) >= _MIN_PDF_TEXT_CHARS:
        return text

    try:
        text2 = _extract_pdf_pymupdf_text(file_path)
    except Exception:
        text2 = ""
    if len(text2) >= _MIN_PDF_TEXT_CHARS:
        return text2

    text3 = _extract_pdf_ocr(file_path)
    if not text3:
        raise ValueError(
            "PDF 未能识别出文字（可能为纯图且 OCR 无结果、分辨率过低或缺少依赖）。"
            "请确认已安装：PyMuPDF、rapidocr-onnxruntime、Pillow。"
        )
    return text3


def _read_pdf(path: Path) -> str:
    return _extract_pdf(str(path))


def _read_docx(path: Path) -> str:
    from docx import Document

    doc = Document(str(path))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()
