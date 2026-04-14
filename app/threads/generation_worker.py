from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal

from app.services.report_generation_service import ReportGenerationService
from app.storage.settings_store import AppSettings


class GenerationWorker(QObject):
    progress = Signal(str)
    succeeded = Signal(dict)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        service: ReportGenerationService,
        company_name: str,
        user_requirement: str,
        settings: AppSettings,
    ) -> None:
        super().__init__()
        self.service = service
        self.company_name = company_name
        self.user_requirement = user_requirement
        self.settings = settings

    def run(self) -> None:
        try:
            result = self.service.generate(
                self.company_name,
                self.user_requirement,
                self.settings,
                progress_callback=self.progress.emit,
            )
            result["html_path"] = str(Path(result["html_path"]))
            self.succeeded.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()
