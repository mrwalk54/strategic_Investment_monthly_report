from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from app.services.company_context_service import CompanyContextService
from app.storage.settings_store import AppSettings


class BusinessProfileWorker(QObject):
    succeeded = Signal(str, str, list)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        service: CompanyContextService,
        company_name: str,
        user_requirement: str,
        settings: AppSettings,
        infer_mode: str,
        attachment_paths: list[str],
    ) -> None:
        super().__init__()
        self.service = service
        self.company_name = company_name
        self.user_requirement = user_requirement
        self.settings = settings
        self.infer_mode = infer_mode
        self.attachment_paths = attachment_paths

    def run(self) -> None:
        try:
            summary, sources = self.service.infer_business_profile(
                company_name=self.company_name,
                user_requirement=self.user_requirement,
                settings=self.settings,
                mode=self.infer_mode,
                attachment_paths=self.attachment_paths,
            )
            self.succeeded.emit(self.company_name, summary, sources)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()
