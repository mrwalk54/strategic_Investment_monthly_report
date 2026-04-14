from app.storage.settings_store import AppSettings


def validate_generation_prerequisites(company_name: str, settings: AppSettings) -> str | None:
    if not company_name.strip():
        return "请先在设置页添加公司名称。"
    if not settings.api_key.strip():
        return "请先在设置页填写并保存 API Key。"
    return None
