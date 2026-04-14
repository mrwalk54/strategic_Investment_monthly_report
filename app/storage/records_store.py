from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class ReportRecord:
    record_id: str
    created_at: str
    company_name: str
    requirement: str
    html_path: str
    pdf_path: str
    status: str


class RecordsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def list_all(self) -> list[ReportRecord]:
        if not self.path.exists():
            return []
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        return [ReportRecord(**item) for item in payload]

    def append(self, record: ReportRecord) -> None:
        records = self.list_all()
        records.insert(0, record)
        self.save_all(records)

    def save_all(self, records: list[ReportRecord]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        serialized = [asdict(item) for item in records]
        self.path.write_text(json.dumps(serialized, ensure_ascii=False, indent=2), encoding="utf-8")

    def update_pdf_path(self, record_id: str, pdf_path: str) -> None:
        records = self.list_all()
        for item in records:
            if item.record_id == record_id:
                item.pdf_path = pdf_path
                break
        self.save_all(records)
