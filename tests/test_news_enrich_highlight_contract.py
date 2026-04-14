from app.services.news_pipeline_service import NewsPipelineService


def test_normalize_enriched_items_orders_by_id_and_sanitizes_terms():
    raw = [
        {"id": 2, "title": "乙", "summary": "s2", "highlight_terms": ["b", "b", ""]},
        {"id": 1, "title": "甲", "summary": "s1", "highlight_terms": ["a1", "a2"]},
    ]
    out = NewsPipelineService._normalize_enriched_items(raw, 2)
    assert [x["id"] for x in out] == [1, 2]
    assert out[0]["highlight_terms"] == ["a1", "a2"]
    assert out[1]["highlight_terms"] == ["b"]


def test_all_items_have_highlight_terms_requires_two_each():
    ok = [
        {"id": 1, "highlight_terms": ["x", "y"]},
        {"id": 2, "highlight_terms": ["a", "b"]},
    ]
    bad = [{"id": 1, "highlight_terms": ["only"]}]
    assert NewsPipelineService._all_items_have_highlight_terms(ok) is True
    assert NewsPipelineService._all_items_have_highlight_terms(bad) is False
