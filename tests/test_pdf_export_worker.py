import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtCore")

from app.threads.pdf_export_worker import PdfExportWorker


def test_pdf_export_worker_run_emits_succeeded_with_path_string(tmp_path: Path):
    service = MagicMock()
    html = tmp_path / "report.html"
    out = tmp_path / "report.pdf"
    service.export_pdf.return_value = out

    worker = PdfExportWorker(service, html, "rec-1")
    got: list[str] = []
    worker.succeeded.connect(lambda p: got.append(p))
    errors: list[str] = []
    worker.failed.connect(errors.append)
    worker.run()

    service.export_pdf.assert_called_once()
    assert got == [str(out)]
    assert errors == []


def test_pdf_export_worker_run_emits_failed_on_exception(tmp_path: Path):
    service = MagicMock()
    service.export_pdf.side_effect = RuntimeError("boom")

    worker = PdfExportWorker(service, tmp_path / "report.html", None)
    got: list[str] = []
    worker.succeeded.connect(lambda p: got.append(p))
    errors: list[str] = []
    worker.failed.connect(errors.append)
    worker.run()

    assert got == []
    assert errors == ["boom"]
