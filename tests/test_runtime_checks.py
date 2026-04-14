from app.services.runtime_checks import validate_generation_prerequisites
from app.storage.settings_store import AppSettings


def test_validate_generation_prerequisites_requires_api_key():
    settings = AppSettings(api_key="")
    message = validate_generation_prerequisites("四川发展", settings)
    assert message == "请先在设置页填写并保存 API Key。"


def test_validate_generation_prerequisites_requires_company_name():
    settings = AppSettings(api_key="sk-test")
    message = validate_generation_prerequisites("", settings)
    assert message == "请先在设置页添加公司名称。"


def test_validate_generation_prerequisites_passes_when_ready():
    settings = AppSettings(api_key="sk-test")
    assert validate_generation_prerequisites("四川发展", settings) is None
