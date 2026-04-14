"""新闻摘要与战略解读字数约束。"""

from app.services.text_limits import (
    MAX_NEWS_SUMMARY_CHARS,
    MAX_STRATEGIC_POINT_CHARS,
    clamp_max_chars,
    enforce_strategic_interpretation_points,
)


def test_clamp_max_chars_truncates_cjk_at_limit():
    s = "字" * 250
    out = clamp_max_chars(s, MAX_NEWS_SUMMARY_CHARS)
    assert len(out) == MAX_NEWS_SUMMARY_CHARS
    assert out == "字" * MAX_NEWS_SUMMARY_CHARS


def test_clamp_max_chars_short_unchanged():
    assert clamp_max_chars("短摘要。", MAX_NEWS_SUMMARY_CHARS) == "短摘要。"


def test_enforce_strategic_multiline_each_point_capped():
    text = "测" * 25 + "\n" + "试" * 30
    out = enforce_strategic_interpretation_points(text, MAX_STRATEGIC_POINT_CHARS)
    lines = out.split("\n")
    assert len(lines) == 2
    assert len(lines[0]) == MAX_STRATEGIC_POINT_CHARS
    assert len(lines[1]) == MAX_STRATEGIC_POINT_CHARS


def test_enforce_strategic_semicolon_split_each_capped():
    a = "甲" * 30
    b = "乙" * 25
    out = enforce_strategic_interpretation_points(f"{a}；{b}", MAX_STRATEGIC_POINT_CHARS)
    parts = out.split("；")
    assert len(parts) == 2
    assert len(parts[0]) == MAX_STRATEGIC_POINT_CHARS
    assert len(parts[1]) == MAX_STRATEGIC_POINT_CHARS


def test_enforce_strategic_single_segment_no_semicolon_unchanged():
    single = "这是一段没有分号也没有换行的连续战略表述。"
    assert enforce_strategic_interpretation_points(single, MAX_STRATEGIC_POINT_CHARS) == single
