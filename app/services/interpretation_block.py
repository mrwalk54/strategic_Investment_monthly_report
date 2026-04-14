"""首页「战投部解读」总分结构：导语 + 三分点（版心内展示用短句）。"""

from __future__ import annotations

from typing import Any

from app.services.text_limits import clamp_max_chars

# 首页战投解读三分点正文：略长于战略摘要分点，避免版面上半句截断
MAX_INTERPRETATION_POINT_BODY_CHARS = 72

# 版心约 190mm，横向三栏时单栏较窄：分点偏长或总量偏大则用竖向（整行 + 右侧竖条总括）
_HORIZONTAL_MAX_SINGLE_BODY_CHARS = 14
_HORIZONTAL_MAX_SUM_BODY_CHARS = 38


def choose_interpretation_layout(points: list[dict[str, str]]) -> str:
    """
    按分点正文长度自动选版式，无需用户手选。
    偏短、总字数少 → 横向三栏；否则 → 竖向总分。
    """
    bodies = [str((p or {}).get("body") or "").strip() for p in points]
    if len(bodies) < 3:
        return "vertical"
    mx = max(len(b) for b in bodies)
    total = sum(len(b) for b in bodies)
    if mx <= _HORIZONTAL_MAX_SINGLE_BODY_CHARS and total <= _HORIZONTAL_MAX_SUM_BODY_CHARS:
        return "horizontal"
    return "vertical"


def _first_section_summary(sections: dict[str, Any], *keys: str) -> str:
    for k in keys:
        items = sections.get(k) or []
        if items:
            s = getattr(items[0], "summary", "") or ""
            if str(s).strip():
                return str(s).strip()
    return ""


def build_interpretation_headline(company_name: str, agriculture_headline: str) -> str:
    cn = (company_name or "公司").strip() or "公司"
    ag = (agriculture_headline or "").strip()
    if ag:
        short = clamp_max_chars(ag, 12)
        text = f"{cn}可结合「{short}」等公开动态，关注以下要点："
    else:
        text = f"{cn}可结合本月公开信息，关注以下要点："
    return clamp_max_chars(text, 56)


def build_interpretation_points(sections: dict[str, Any], company_context: dict[str, Any]) -> list[dict[str, str]]:
    """
    三分点：政策←宏观新闻、产业←农业新闻；业务研判优先取资管/安全/省企等栏目新闻摘要，
    避免第三行整段来自「公司业务自述」导致满屏公司通稿口吻。
    """
    lim = MAX_INTERPRETATION_POINT_BODY_CHARS
    macro = sections.get("国内宏观") or []
    ag = sections.get("农业经营") or []
    s1 = clamp_max_chars(macro[0].summary if macro else "", lim) or "待补充宏观要点。"
    s2 = clamp_max_chars(ag[0].summary if ag else "", lim) or "待补充产业要点。"

    s3_raw = _first_section_summary(sections, "资管市场", "安全应急", "省企动态")
    if not s3_raw:
        biz = (company_context.get("business_summary") or "").strip()
        s3_raw = biz.replace("\n", "；") if biz else ""
    s3 = clamp_max_chars(s3_raw, lim) if s3_raw else "待结合行业与资本市场公开信息补充业务研判。"

    return [
        {"label": "政策\n信息", "topic": "政策信息", "body": s1},
        {"label": "产业\n趋势", "topic": "产业趋势", "body": s2},
        {"label": "业务\n研判", "topic": "业务研判", "body": s3},
    ]
