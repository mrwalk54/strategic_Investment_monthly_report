from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path
import shutil

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.services.interpretation_block import (
    build_interpretation_headline,
    build_interpretation_points,
    choose_interpretation_layout,
)
from app.services.snippet_text import build_arrow_three_lines, strip_snippet_truncation_markers
from app.services.text_limits import MAX_NEWS_SUMMARY_CHARS, clamp_max_chars, enforce_strategic_interpretation_points


class ReportBuilderService:
    def __init__(self, output_root: Path) -> None:
        self.output_root = Path(output_root)
        self.template_root = Path(__file__).resolve().parents[2] / "templates" / "report_v1"
        self.env = Environment(
            loader=FileSystemLoader(self.template_root),
            autoescape=select_autoescape(["html"]),
        )
        self.env.filters["highlight_terms"] = self._highlight_terms

    @staticmethod
    def _highlight_terms(text: str, terms: list[str] | None) -> str:
        escaped_text = escape(text or "")
        if not terms:
            return escaped_text
        unique_terms = []
        for term in terms:
            cleaned = (term or "").strip()
            if cleaned and cleaned not in unique_terms:
                unique_terms.append(cleaned)
        for term in sorted(unique_terms, key=len, reverse=True):
            escaped_term = escape(term)
            escaped_text = escaped_text.replace(escaped_term, f"<strong>{escaped_term}</strong>")
        return escaped_text

    def build(self, report_data: dict) -> Path:
        self.output_root.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.template_root / "styles.css", self.output_root / "styles.css")
        template = self.env.get_template("report.html")
        issue = datetime.now().strftime("%Y年%m月")
        payload = dict(report_data)
        sections = payload.get("sections") or {}
        for _name, items in sections.items():
            for it in items:
                it.title = strip_snippet_truncation_markers(it.title)
                it.summary = clamp_max_chars(
                    strip_snippet_truncation_markers(it.summary), MAX_NEWS_SUMMARY_CHARS
                )
        ag = sections.get("农业经营") or []
        if ag:
            t0, s0 = ag[0].title, ag[0].summary
        else:
            t0, s0 = "", ""
        a1, a2, a3 = build_arrow_three_lines(t0, s0)
        payload["arrow_line1"], payload["arrow_line2"], payload["arrow_line3"] = a1, a2, a3
        cc = dict(payload.get("company_context") or {})
        if cc.get("business_summary"):
            cc["business_summary"] = enforce_strategic_interpretation_points(
                strip_snippet_truncation_markers(cc["business_summary"])
            )
        payload["company_context"] = cc
        ag0_title = ag[0].title if ag else ""
        payload["interpretation_headline"] = build_interpretation_headline(
            str(cc.get("company_name") or ""),
            ag0_title,
        )
        payload["interpretation_points"] = build_interpretation_points(sections, cc)
        payload["interpretation_layout"] = choose_interpretation_layout(payload["interpretation_points"])
        rendered = template.render(issue=issue, **payload)
        html_path = self.output_root / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_战投月报.html"
        html_path.write_text(rendered, encoding="utf-8")
        return html_path
