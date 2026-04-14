"""PDF 导出：Chromium/Edge 无头后备（不依赖本机已装 WeasyPrint 系统库）。"""

import subprocess
import sys
import types
from pathlib import Path
from app.services.pdf_export_service import PdfExportService, find_chromium_pdf_executable


def test_find_chromium_pdf_executable_respects_env(monkeypatch, tmp_path: Path) -> None:
    fake = tmp_path / "browser.exe"
    fake.write_bytes(b"")
    monkeypatch.setenv("STRATEGIC_REPORT_PDF_BROWSER", str(fake))
    assert find_chromium_pdf_executable() == str(fake)


def test_pdf_export_falls_back_to_chromium_when_weasy_fails(monkeypatch, tmp_path: Path) -> None:
    fake_weasy = types.ModuleType("weasyprint")

    class HTML:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def write_pdf(self, _path: str) -> None:
            raise OSError("simulated weasyprint failure")

    fake_weasy.HTML = HTML
    monkeypatch.delitem(sys.modules, "weasyprint", raising=False)
    monkeypatch.setitem(sys.modules, "weasyprint", fake_weasy)

    fake_browser = tmp_path / "chrome.exe"
    fake_browser.write_bytes(b"")

    def fake_which(_cmd: str) -> None:
        return None

    def fake_find_chromium() -> str:
        return str(fake_browser)

    def fake_run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert "--no-pdf-header-footer" in cmd
        pdf_out: Path | None = None
        for a in cmd:
            if isinstance(a, str) and a.startswith("--print-to-pdf="):
                pdf_out = Path(a.split("=", 1)[1])
                break
        assert pdf_out is not None
        pdf_out.write_bytes(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr("app.services.pdf_export_service.shutil.which", fake_which)
    monkeypatch.setattr(
        "app.services.pdf_export_service.find_chromium_pdf_executable",
        fake_find_chromium,
    )
    monkeypatch.setattr("app.services.pdf_export_service.subprocess.run", fake_run)

    html = tmp_path / "rep.html"
    html.write_text(
        '<!doctype html><html><body><div class="report-root">'
        '<section class="page"><p>x</p></section></div></body></html>',
        encoding="utf-8",
    )
    out = PdfExportService().export(html)
    assert out.suffix == ".pdf"
    assert out.read_bytes().startswith(b"%PDF")
