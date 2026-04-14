from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class AppSettings:
    api_key: str = ""
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    company_names: list[str] = field(default_factory=lambda: ["四川省国投公司"])
    business_profiles: dict[str, str] = field(default_factory=dict)
    business_profile_attachments: dict[str, list[str]] = field(default_factory=dict)
    business_profile_infer_mode: str = "mixed"


class SettingsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> AppSettings:
        if not self.path.exists():
            settings = AppSettings()
            self.save(settings)
            return settings

        payload = json.loads(self.path.read_text(encoding="utf-8"))
        raw_attach = dict(payload.get("business_profile_attachments", {}))
        attachments: dict[str, list[str]] = {}
        for k, v in raw_attach.items():
            key = str(k).strip()
            if not key:
                continue
            if isinstance(v, list):
                attachments[key] = [str(p) for p in v if str(p).strip()]
            else:
                attachments[key] = []
        return AppSettings(
            api_key=payload.get("api_key", ""),
            base_url=payload.get("base_url", "https://api.openai.com/v1"),
            model=payload.get("model", "gpt-4o-mini"),
            company_names=list(payload.get("company_names", ["四川省国投公司"])),
            business_profiles={
                str(k): str(v)
                for k, v in dict(payload.get("business_profiles", {})).items()
                if str(k).strip()
            },
            business_profile_attachments=attachments,
            business_profile_infer_mode=str(payload.get("business_profile_infer_mode", "mixed") or "mixed"),
        )

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(asdict(settings), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add_company(self, company_name: str) -> None:
        normalized = company_name.strip()
        if not normalized:
            return
        settings = self.load()
        if normalized not in settings.company_names:
            settings.company_names.append(normalized)
            self.save(settings)
