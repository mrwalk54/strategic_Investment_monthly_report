from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal

from app.services.report_generation_service import ReportGenerationService


class PdfExportWorker(QObject):
    """在后台线程中执行 HTML→PDF，避免阻塞 GUI。"""

    succeeded = Signal(str)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        service: ReportGenerationService,
        html_path: Path,
        record_id: str | None,
    ) -> None:
        super().__init__()
        self.service = service
        self.html_path = Path(html_path)
        self.record_id = record_id

    def run(self) -> None:
        try:
            pdf_path = self.service.export_pdf(self.html_path, self.record_id)
            self.succeeded.emit(str(pdf_path))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()
