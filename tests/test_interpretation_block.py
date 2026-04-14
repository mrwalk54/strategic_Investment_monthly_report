from app.services.interpretation_block import (
    build_interpretation_headline,
    build_interpretation_points,
    choose_interpretation_layout,
)
from app.services.news_pipeline_service import NewsItem


def test_choose_interpretation_layout_horizontal_when_points_are_compact():
    pts = [
        {"label": "a", "topic": "政策信息", "body": "短句一。"},
        {"label": "b", "topic": "产业趋势", "body": "短句二。"},
        {"label": "c", "topic": "业务研判", "body": "短。"},
    ]
    assert choose_interpretation_layout(pts) == "horizontal"


def test_choose_interpretation_layout_vertical_when_any_body_is_long():
    pts = [
        {"label": "a", "topic": "政策信息", "body": "x" * 15},
        {"label": "b", "topic": "产业趋势", "body": "短"},
        {"label": "c", "topic": "业务研判", "body": "短"},
    ]
    assert choose_interpretation_layout(pts) == "vertical"


def test_choose_interpretation_layout_vertical_when_total_text_is_long():
    # 单条未超长，但三栏总字数过大 → 仍用竖向以免栏内过于拥挤
    pts = [
        {"label": "a", "topic": "政策信息", "body": "x" * 14},
        {"label": "b", "topic": "产业趋势", "body": "y" * 14},
        {"label": "c", "topic": "业务研判", "body": "z" * 14},
    ]
    assert choose_interpretation_layout(pts) == "vertical"


def test_choose_interpretation_layout_vertical_when_fewer_than_three_points():
    assert choose_interpretation_layout([{"body": "a"}, {"body": "b"}]) == "vertical"


def test_build_interpretation_headline_contains_company():
    h = build_interpretation_headline("川发展", "肉牛价格动态")
    assert "川发展" in h
    assert "肉牛" in h


def test_build_interpretation_points_third_row_prefers_other_sections_not_business_summary():
    macro = [
        NewsItem(title="m1", summary="宏观政策摘要句。", source="s", score=1.0),
    ]
    ag = [NewsItem(title="a1", summary="农牧产业趋势句。", source="s", score=1.0)]
    zm = [NewsItem(title="z1", summary="股权投资与一级市场募资动态。", source="s", score=1.0)]
    sections = {
        "国内宏观": macro,
        "农业经营": ag,
        "资管市场": zm,
        "安全应急": [],
        "省企动态": [],
    }
    cc = {"business_summary": "本公司内部经营与党建宣传用语，不应占满业务研判格。"}
    pts = build_interpretation_points(sections, cc)
    assert pts[0]["body"] == macro[0].summary
    assert pts[1]["body"] == ag[0].summary
    assert pts[2]["body"] == zm[0].summary
    assert "本公司内部" not in pts[2]["body"]


def test_build_interpretation_points_third_row_falls_back_to_business_summary_when_no_extra_sections():
    macro = [
        NewsItem(title="m1", summary="宏观一句。", source="s", score=1.0),
    ]
    ag = [NewsItem(title="a1", summary="农业一句。", source="s", score=1.0)]
    sections = {
        "国内宏观": macro,
        "农业经营": ag,
        "资管市场": [],
        "安全应急": [],
        "省企动态": [],
    }
    cc = {"business_summary": "仅在没有其它栏目新闻时作为研判补充。"}
    pts = build_interpretation_points(sections, cc)
    assert cc["business_summary"] in pts[2]["body"]
