import json

from app.services.news_pipeline_service import NewsPipelineService
from app.services.text_limits import MAX_NEWS_SUMMARY_CHARS


def test_build_queries_are_industry_first_without_company_name():
    """检索词不以公司全称起头，避免搜到大量企业通稿。"""
    company = "四川省国有资产投资管理有限责任公司"
    for section in ("国内宏观", "农业经营", "资管市场", "安全应急", "省企动态"):
        qs = NewsPipelineService._build_queries(section, company, "现代农牧业")
        assert qs
        assert all(company not in q for q in qs), section


def test_news_pipeline_llm_rerank_reorders_candidates_before_enrich():
    """有 API Key 时先走 LLM 重排序，再 enrich；order 决定入选条目的先后。"""
    candidates = [
        {"title": "条目甲", "href": "https://a.example", "body": "甲正文"},
        {"title": "条目乙", "href": "https://b.example", "body": "乙正文"},
        {"title": "条目丙", "href": "https://c.example", "body": "丙正文"},
    ]

    enrich_calls: list[int] = []

    def chat(prompt: str) -> str:
        if prompt.startswith("[NEWS_RERANK_ONLY]"):
            return json.dumps({"order": [3, 1, 2]}, ensure_ascii=False)
        enrich_calls.append(1)
        # 首轮仅 1 个关键词，触发 enrich 内二次 LLM 修正
        if len(enrich_calls) == 1:
            return json.dumps(
                {
                    "items": [
                        {"id": 1, "title": "富3", "summary": "摘3", "highlight_terms": ["h3"]},
                        {"id": 2, "title": "富1", "summary": "摘1", "highlight_terms": ["h1"]},
                        {"id": 3, "title": "富2", "summary": "摘2", "highlight_terms": ["h2"]},
                    ]
                },
                ensure_ascii=False,
            )
        return json.dumps(
            {
                "items": [
                    {"id": 1, "title": "富3", "summary": "摘3", "highlight_terms": ["富3", "摘3"]},
                    {"id": 2, "title": "富1", "summary": "摘1", "highlight_terms": ["富1", "摘1"]},
                    {"id": 3, "title": "富2", "summary": "摘2", "highlight_terms": ["富2", "摘2"]},
                ]
            },
            ensure_ascii=False,
        )

    service = NewsPipelineService(search_backend=lambda _q, _m: candidates)
    service.set_llm_config("k", "https://api.example.com/v1", "gpt-test")
    service._chat_completion = chat  # type: ignore[method-assign]

    items = service._build_section_items("国内宏观", "四川发展", "", "公司业务摘要", 3)

    assert items[0].title == "富3"
    assert items[0].summary == "摘3"
    assert items[1].title == "富1"
    assert items[2].title == "富2"
    assert service.last_run_stats["国内宏观"].get("rerank") == "llm"
    assert len(items[0].highlight_terms) >= 2


def test_news_pipeline_rerank_falls_back_to_heuristic_on_bad_json():
    candidates = [
        {"title": "条目甲", "href": "https://a.example", "body": "甲正文"},
        {"title": "条目乙", "href": "https://b.example", "body": "乙正文"},
    ]

    enrich_n = 0

    def chat(prompt: str) -> str:
        nonlocal enrich_n
        if prompt.startswith("[NEWS_RERANK_ONLY]"):
            return "not-json"
        enrich_n += 1
        if enrich_n == 1:
            return json.dumps(
                {
                    "items": [
                        {"id": 1, "title": "富1", "summary": "摘1", "highlight_terms": []},
                        {"id": 2, "title": "富2", "summary": "摘2", "highlight_terms": []},
                    ]
                },
                ensure_ascii=False,
            )
        return json.dumps(
            {
                "items": [
                    {"id": 1, "title": "富1", "summary": "摘1", "highlight_terms": ["富1", "摘1"]},
                    {"id": 2, "title": "富2", "summary": "摘2", "highlight_terms": ["富2", "摘2"]},
                ]
            },
            ensure_ascii=False,
        )

    service = NewsPipelineService(search_backend=lambda _q, _m: candidates)
    service.set_llm_config("k", "https://api.example.com/v1", "gpt-test")
    service._chat_completion = chat  # type: ignore[method-assign]

    items = service._build_section_items("国内宏观", "四川发展", "低空经济", "摘要", 2)

    assert service.last_run_stats["国内宏观"].get("rerank") == "llm_fallback"
    assert len(items) == 2
    assert all(it.title.startswith("富") for it in items)
    assert len(items[0].highlight_terms) >= 2


def test_news_pipeline_generates_strict_counts_with_mock_search():
    fake_items = [
        {
            "title": "四川发展布局低空经济基金",
            "href": "https://example.com/a",
            "body": "公司本月关注低空经济与应急装备产业协同。",
            "source": "example",
        },
        {
            "title": "四川发展参与省内并购整合",
            "href": "https://example.com/b",
            "body": "围绕产业链关键环节推进资本运作。",
            "source": "example",
        },
        {
            "title": "四川发展推动数字化项目",
            "href": "https://example.com/c",
            "body": "企业数智化改造项目进展明显。",
            "source": "example",
        },
    ]

    full_summary = (
        "该动态显示公司在低空经济基金与应急装备协同方面持续加码，"
        "并与主营产业投资形成直接联动，不应在中途被截断。"
    )

    def fake_enricher(_section, _company, _req, _biz, items):
        output = []
        for idx, it in enumerate(items, start=1):
            output.append(
                {
                    "title": f"重写标题{idx}",
                    "summary": full_summary,
                    "highlight_terms": ["低空经济", "应急装备", "产业投资"],
                }
            )
        return output

    service = NewsPipelineService(search_backend=lambda _q, _max: fake_items, llm_enricher=fake_enricher)
    sections = service.generate("四川发展", "低空经济", "公司聚焦产业投资")

    assert len(sections["国内宏观"]) == 3
    assert len(sections["农业经营"]) == 2
    assert len(sections["资管市场"]) == 3
    assert len(sections["安全应急"]) == 2
    assert len(sections["省企动态"]) == 2
    assert sections["国内宏观"][0].title.startswith("重写标题")
    assert sections["国内宏观"][0].summary == full_summary
    assert sections["国内宏观"][0].highlight_terms == ["低空经济", "应急装备", "产业投资"]
    assert "联动" in sections["国内宏观"][0].summary
    assert not hasattr(sections["国内宏观"][0], "audit_opinion")
    assert not hasattr(sections["国内宏观"][0], "relevance_reason")


def test_news_item_summary_is_capped_at_two_hundred_chars():
    long_body = "讯" * 400
    fake_items = [
        {
            "title": "长摘要测试",
            "href": "https://example.com/long",
            "body": long_body,
            "source": "example",
        },
    ]

    def fake_enricher(_section, _company, _req, _biz, items):
        return [{"id": 1, "title": "重写", "summary": "摘" * 180, "highlight_terms": ["重写", "摘要"]}]

    service = NewsPipelineService(search_backend=lambda _q, _max: fake_items, llm_enricher=fake_enricher)
    sections = service.generate("四川发展", "", "摘要")
    assert len(sections["国内宏观"][0].summary) == MAX_NEWS_SUMMARY_CHARS
    assert sections["国内宏观"][0].summary == "摘" * MAX_NEWS_SUMMARY_CHARS
