from app.services.news_pipeline_service import load_report_schema


def test_report_schema_has_expected_strict_section_counts():
    schema = load_report_schema()
    assert schema["国内宏观"]["count"] == 3
    assert schema["农业经营"]["count"] == 2
    assert schema["资管市场"]["count"] == 3
    assert schema["安全应急"]["count"] == 2
    assert schema["省企动态"]["count"] == 2
