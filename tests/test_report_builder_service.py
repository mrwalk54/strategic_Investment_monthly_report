import re
from pathlib import Path

from app.services.news_pipeline_service import NewsPipelineService
from app.services.report_builder_service import ReportBuilderService


def test_report_builder_creates_html_with_required_sections(tmp_path: Path):
    fake_items = [
        {"title": "四川发展产业新闻", "href": "https://example.com/1", "body": "推进产业协同。", "source": "example"}
    ]

    def fake_enricher(_section, _company, _req, _biz, _items):
        return [
            {
                "title": "产业协同动态",
                "summary": "公司围绕低空经济推进产业协同，并与基金管理业务形成联动。",
                "highlight_terms": ["低空经济", "基金管理"],
            }
        ]

    news = NewsPipelineService(
        search_backend=lambda _q, _m: fake_items,
        llm_enricher=fake_enricher,
    ).generate(
        "四川发展",
        "关注低空经济",
        "公司主营产业投资与基金管理",
    )
    report_data = {
        "company_context": {
            "company_name": "四川发展",
            "business_summary": "聚焦产业投资与基金管理。",
            "key_topics": ["低空经济", "数字化"],
        },
        "sections": news,
        "market_charts": [],
    }
    builder = ReportBuilderService(output_root=tmp_path)
    html_path = builder.build(report_data)
    html = html_path.read_text(encoding="utf-8")

    assert "国内宏观" in html
    assert "农业经营" in html
    assert "资管市场" in html
    assert "安全应急" in html
    assert "省企动态" in html
    assert "相关性：" not in html
    assert "审核：" not in html
    assert "<strong>低空经济</strong>" in html
    assert "<strong>基金管理</strong>" in html
    assert "肉牛价格" not in html
    assert "上行周期" not in html
    assert "interpretation-headline" in html
    assert "interpretation-vertical" in html
    assert "page-no" not in html
    # 正文与图表分区：两个顶层 section（`page` 与 `page page-charts-only`，后者 class 中 page 后仍有类名）
    assert len(re.findall(r'<section\s+class="page(?:\s+page-charts-only)?"', html)) == 2


def test_report_builder_interpretation_horizontal_layout(tmp_path: Path):
    fake_items = [
        {"title": "新闻", "href": "https://example.com/1", "body": "正文。", "source": "example"}
    ]

    def fake_enricher(_section, _company, _req, _biz, _items):
        return [{"title": "标题", "summary": "摘要一句。", "highlight_terms": ["标题", "摘要"]}]

    news = NewsPipelineService(
        search_backend=lambda _q, _m: fake_items,
        llm_enricher=fake_enricher,
    ).generate("测试公司", "", "业务摘要")
    report_data = {
        "company_context": {
            "company_name": "测试公司",
            "business_summary": "业务要点。",
            "key_topics": [],
        },
        "sections": news,
        "market_charts": [],
    }
    html = ReportBuilderService(output_root=tmp_path).build(report_data).read_text(encoding="utf-8")
    assert "interpretation-horizontal" in html
    assert "interpretation-vertical" not in html
    assert "page-no" not in html
