import json
from pathlib import Path

from app.services.business_profile_infer import INFER_MODE_ATTACHMENTS_ONLY, INFER_MODE_NETWORK_ONLY
from app.services.company_context_service import CompanyContextService
from app.storage.settings_store import AppSettings


def test_ddgs_infer_uses_expanded_queries():
    seen: list[str] = []

    def ddgs(q: str, _m: int) -> list[dict]:
        seen.append(q)
        return []

    service = CompanyContextService()
    service._ddgs_search = ddgs
    settings = AppSettings()
    service.infer_business_profile("某省属平台", "", settings, mode=INFER_MODE_NETWORK_ONLY)

    assert any("投资基金" in q for q in seen)
    assert any("战略合作" in q for q in seen)


def test_infer_network_only_prompt_includes_evidence_and_writing_rules():
    captured: dict[str, str] = {}

    def capture(p: str, _s: AppSettings) -> str:
        if p.startswith("[BUSINESS_DDGS_RERANK_ONLY]"):
            return json.dumps({"order": [1]}, ensure_ascii=False)
        captured["prompt"] = p
        return "模型总结：聚焦产业投资与区域协同。"

    service = CompanyContextService()
    service._ddgs_search = lambda _q, _m: [
        {
            "title": "投资动态",
            "href": "https://example.com/a",
            "body": "该公司发起设立了新兴产业基金，重点投向高端制造与数字化。",
        }
    ]
    service._chat_completion = capture
    settings = AppSettings(api_key="k", base_url="https://example.com/v1", model="gpt-test")

    service.infer_business_profile("四川发展", "关注制造", settings, mode=INFER_MODE_NETWORK_ONLY)

    p = captured["prompt"]
    assert "snippet" in p
    assert "程序拼接摘要" in p
    assert "本月公开信息显示" in p
    assert "写作禁区" in p or "禁止" in p


def test_infer_network_only_appends_notice_when_llm_fails():
    service = CompanyContextService()
    service._ddgs_search = lambda _q, _m: [
        {"title": "t", "href": "https://example.com/x", "body": "正文片段用于摘要。"},
    ]

    def boom(_p: str, _s: AppSettings) -> str:
        raise RuntimeError("down")

    service._chat_completion = boom
    settings = AppSettings(api_key="k", base_url="https://example.com/v1", model="gpt-test")
    summary, _sources = service.infer_business_profile("川发展", "", settings, mode=INFER_MODE_NETWORK_ONLY)

    assert "本月公开信息显示" in summary
    assert "[提示]" in summary
    assert "未由模型改写" in summary
    assert "原因" in summary
    assert "down" in summary


def test_sanitize_llm_error_detail_redacts_secrets():
    exc = RuntimeError("err Bearer sk-abcdefghijklmnopqrstuvwxyz0123456789 tail")
    t = CompanyContextService._sanitize_llm_error_detail(exc)
    assert "Bearer ***" in t
    assert "sk-abcdefghijklmnopqrstuvwxyz0123456789" not in t


def test_sanitize_llm_error_detail_adds_hint_on_read_timeout():
    exc = RuntimeError("The read operation timed out")
    t = CompanyContextService._sanitize_llm_error_detail(exc)
    assert "read operation timed" in t.lower() or "timed" in t.lower()
    assert "常见原因" in t


def test_company_context_service_returns_structured_payload():
    service = CompanyContextService()
    service._ddgs_search = lambda _q, _m: [
        {"title": "四川发展投资动态", "href": "https://example.com/ctx", "body": "四川发展推进低空经济相关投资。"}
    ]
    settings = AppSettings()
    data = service.build_context("四川发展", "关注低空经济", settings)

    assert data["company_name"] == "四川发展"
    assert "business_summary" in data
    assert isinstance(data["key_topics"], list)


def test_company_context_service_prefers_saved_business_profile():
    service = CompanyContextService()
    service._ddgs_search = lambda _q, _m: []
    settings = AppSettings(
        business_profiles={"四川发展": "已保存推测：公司聚焦产业投资、基金管理与区域协同。"}
    )
    data = service.build_context("四川发展", "关注低空经济", settings)

    assert data["business_summary"] == "已保存推测：公司聚焦产业投资、基金管理与区域协同。"
    assert data["sources"] == []


def test_business_infer_ddgs_llm_rerank_reorders_sources():
    pool = [
        {"title": "条目甲", "href": "https://a.example", "body": "甲"},
        {"title": "条目乙", "href": "https://b.example", "body": "乙"},
        {"title": "条目丙", "href": "https://c.example", "body": "丙"},
    ]

    def chat(p: str, _s: AppSettings) -> str:
        if p.startswith("[BUSINESS_DDGS_RERANK_ONLY]"):
            return json.dumps({"order": [3, 1, 2]}, ensure_ascii=False)
        return "总结：产业投资与基金管理为主。"

    service = CompanyContextService()
    service._ddgs_search = lambda _q, _m: pool
    service._chat_completion = chat  # type: ignore[method-assign]
    settings = AppSettings(api_key="k", base_url="https://example.com/v1", model="gpt-test")

    _summary, sources = service.infer_business_profile("四川发展", "", settings, mode=INFER_MODE_NETWORK_ONLY)

    assert sources[0]["url"] == "https://c.example"
    assert sources[1]["url"] == "https://a.example"
    assert sources[2]["url"] == "https://b.example"


def test_company_context_service_infer_business_profile_uses_llm():
    service = CompanyContextService()
    service._ddgs_search = lambda _q, _m: [
        {"title": "四川发展投资动态", "href": "https://example.com/ctx", "body": "四川发展推进低空经济相关投资。"}
    ]

    def chat(_p: str, _s: AppSettings) -> str:
        if _p.startswith("[BUSINESS_DDGS_RERANK_ONLY]"):
            return json.dumps({"order": [1]}, ensure_ascii=False)
        return "四川发展以产业投资与基金管理为核心，正拓展低空经济赛道。"

    service._chat_completion = chat  # type: ignore[method-assign]
    settings = AppSettings(api_key="k", base_url="https://example.com/v1", model="gpt-test")

    summary, sources = service.infer_business_profile(
        "四川发展",
        "关注低空经济",
        settings,
        mode=INFER_MODE_NETWORK_ONLY,
    )

    assert "低空经济" in summary
    assert len(sources) == 1


def test_company_context_service_infer_attachments_only_uses_llm(tmp_path: Path):
    p = tmp_path / "brief.txt"
    p.write_text("本公司主营产业投资与基金管理。", encoding="utf-8")

    service = CompanyContextService()
    service._chat_completion = lambda _prompt, _settings: "基于附件：产业投资与基金管理为主业。"
    settings = AppSettings(api_key="k", base_url="https://example.com/v1", model="gpt-test")

    summary, sources = service.infer_business_profile(
        "四川发展",
        "",
        settings,
        mode=INFER_MODE_ATTACHMENTS_ONLY,
        attachment_paths=[str(p)],
    )

    assert "附件" in summary or "主业" in summary
    assert len(sources) == 1
