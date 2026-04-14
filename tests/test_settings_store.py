from pathlib import Path

from app.storage.settings_store import AppSettings, SettingsStore


def test_settings_store_persists_values(tmp_path: Path):
    store = SettingsStore(tmp_path / "settings.json")
    settings = AppSettings(
        api_key="k",
        base_url="https://example.com/v1",
        model="gpt-test",
        company_names=["川发展", "四川国投"],
        business_profiles={"川发展": "聚焦产业投资与资本运作"},
    )
    store.save(settings)

    loaded = store.load()
    assert loaded.api_key == "k"
    assert loaded.base_url == "https://example.com/v1"
    assert loaded.model == "gpt-test"
    assert loaded.company_names == ["川发展", "四川国投"]
    assert loaded.business_profiles == {"川发展": "聚焦产业投资与资本运作"}


def test_settings_store_add_company_deduplicates(tmp_path: Path):
    store = SettingsStore(tmp_path / "settings.json")
    store.add_company("川发展")
    store.add_company(" 川发展 ")

    loaded = store.load()
    assert loaded.company_names.count("川发展") == 1


def test_settings_store_defaults_business_profiles_when_missing(tmp_path: Path):
    store = SettingsStore(tmp_path / "settings.json")
    store.path.parent.mkdir(parents=True, exist_ok=True)
    store.path.write_text(
        '{"api_key":"k","base_url":"https://example.com/v1","model":"gpt-test","company_names":["川发展"]}',
        encoding="utf-8",
    )
    loaded = store.load()
    assert loaded.business_profiles == {}
    assert loaded.business_profile_attachments == {}
    assert loaded.business_profile_infer_mode == "mixed"


def test_settings_store_persists_attachments_and_infer_mode(tmp_path: Path):
    store = SettingsStore(tmp_path / "settings.json")
    settings = AppSettings(
        company_names=["A公司"],
        business_profile_attachments={"A公司": ["data/attachments/a/x.pdf"]},
        business_profile_infer_mode="network_only",
    )
    store.save(settings)
    loaded = store.load()
    assert loaded.business_profile_attachments == {"A公司": ["data/attachments/a/x.pdf"]}
    assert loaded.business_profile_infer_mode == "network_only"
