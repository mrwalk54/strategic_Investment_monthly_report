from app.services.snippet_text import build_arrow_three_lines, strip_snippet_truncation_markers


def test_strip_snippet_truncation_replaces_space_ellipsis():
    s = strip_snippet_truncation_markers(
        '四川发展（控股 ... 经省政府批准设立'
    )
    assert " ... " not in s
    assert "..." not in s
    assert "控股" in s and "经省政府" in s


def test_strip_snippet_truncation_handles_trailing_ellipsis():
    out = strip_snippet_truncation_markers("正文结尾...")
    assert "..." not in out
    assert "正文结尾" in out
    out2 = strip_snippet_truncation_markers("结尾…")
    assert "…" not in out2
    assert "结尾" in out2


def test_build_arrow_three_lines_from_agriculture_headline():
    t1, t2, t3 = build_arrow_three_lines(
        "智慧农业示范",
        "公司在智慧农业与数字化种植方面推进试点，形成区域协同。",
    )
    assert "智慧" in (t1 + t2 + t3)
    assert len(t1) <= 6
    assert len(t3) <= 6
