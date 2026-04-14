"""检索摘要、新闻正文中的截断省略号处理与首页箭头短语文本。"""

from __future__ import annotations

import re


def strip_snippet_truncation_markers(text: str) -> str:
    """
    去掉搜索引擎摘要里常见的截断标记（如 `` ... ``、行尾 ``...``），避免版面上出现未完成句感。
    将孤立的 `` ... `` 换为逗号，便于与前后文衔接。
    """
    s = (text or "").strip()
    s = re.sub(r"\s*\.{3,}\s*", "，", s)
    s = re.sub(r"\s*…{1,}\s*", "，", s)
    s = re.sub(r"\.{2,}\s*$", "", s)
    s = re.sub(r"…{1,}\s*$", "", s)
    return s.strip()


def build_arrow_three_lines(title: str, summary: str) -> tuple[str, str, str]:
    """
    根据「农业经营」板块首条新闻的标题+摘要，生成首页战投部解读右侧箭头三行短语文本。
    每行约 6 个字符（去空白后的字宽），与版心宽度大致匹配；无内容时使用中性占位。
    """
    combined = strip_snippet_truncation_markers(
        f"{(title or '').strip()} {(summary or '').strip()}".strip()
    )
    compact = re.sub(r"\s+", "", combined)
    if not compact:
        return "农业经营", "动态", "跟踪"
    max_line = 6
    chunks: list[str] = []
    for k in range(0, min(len(compact), max_line * 3), max_line):
        chunks.append(compact[k : k + max_line])
    while len(chunks) < 3:
        chunks.append("跟踪")
    return chunks[0], chunks[1], chunks[2]
