"""版式与导出用的正文字数上限（中文按字符计）。"""

from __future__ import annotations

import re

MAX_NEWS_SUMMARY_CHARS = 150
MAX_STRATEGIC_POINT_CHARS = 20


def clamp_max_chars(text: str, max_chars: int) -> str:
    s = (text or "").strip()
    if max_chars <= 0:
        return ""
    if len(s) <= max_chars:
        return s
    return s[:max_chars].rstrip()


def enforce_strategic_interpretation_points(
    text: str, max_per_point: int = MAX_STRATEGIC_POINT_CHARS
) -> str:
    """
    战略解读：若为多行分点，或单行内以中文分号「；」分成多点，则每点不超过 max_per_point 字。
    单段、无分号、无多行时不截断。
    """
    s = (text or "").strip()
    if not s or max_per_point <= 0:
        return s
    lines = [ln.strip() for ln in re.split(r"\n+", s) if ln.strip()]
    if len(lines) > 1:
        return "\n".join(clamp_max_chars(ln, max_per_point) for ln in lines)
    parts = [p.strip() for p in s.split("；") if p.strip()]
    if len(parts) > 1:
        return "；".join(clamp_max_chars(p, max_per_point) for p in parts)
    return s
