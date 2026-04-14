from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from urllib import request
from urllib.error import URLError

from app.services.llm_chat_payload import augment_chat_completion_for_vendor
from app.services.snippet_text import strip_snippet_truncation_markers
from app.services.text_limits import MAX_NEWS_SUMMARY_CHARS, clamp_max_chars

_NEWS_RERANK_PROMPT_PREFIX = "[NEWS_RERANK_ONLY]\n"
_MAX_LLM_RERANK_POOL = 20

try:
    from ddgs import DDGS
except Exception:  # pragma: no cover
    DDGS = None


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = PROJECT_ROOT / "config" / "report_schema.json"
SECTION_QUERIES = {
    "国内宏观": ["宏观政策", "产业投资", "并购基金", "国企改革"],
    "农业经营": ["农牧业", "牦牛", "肉牛", "农产品加工", "畜禽养殖"],
    "资管市场": ["私募股权", "产业基金", "股权投资", "产业资本"],
    "安全应急": ["应急管理", "应急装备", "防灾减灾", "工业安全"],
    "省企动态": ["省属企业", "国企改革", "四川国资", "产业协同"],
}


@dataclass
class NewsItem:
    title: str
    summary: str
    source: str
    score: float
    highlight_terms: list[str] = field(default_factory=list)


def load_report_schema() -> dict:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


class NewsPipelineService:
    """Generate strict-count section items via DDGS search and ranking."""

    def __init__(
        self,
        search_backend: Callable[[str, int], list[dict]] | None = None,
        llm_enricher: Callable[[str, str, str, str, list[dict]], list[dict]] | None = None,
    ) -> None:
        self.schema = load_report_schema()
        self.search_backend = search_backend or self._search_ddgs
        self.llm_enricher = llm_enricher or self._llm_enrich_section
        self.last_run_stats: dict[str, dict] = {}
        self.api_key = ""
        self.base_url = "https://api.openai.com/v1"
        self.model = "gpt-4o-mini"

    def set_llm_config(self, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key.strip()
        self.base_url = (base_url or "https://api.openai.com/v1").strip()
        self.model = (model or "gpt-4o-mini").strip()

    def generate(self, company_name: str, user_requirement: str, business_summary: str) -> dict[str, list[NewsItem]]:
        result: dict[str, list[NewsItem]] = {}
        self.last_run_stats = {}
        for section_name, cfg in self.schema.items():
            count = int(cfg["count"])
            items = self._build_section_items(section_name, company_name, user_requirement, business_summary, count)
            result[section_name] = items
        return result

    def _build_section_items(
        self,
        section_name: str,
        company_name: str,
        user_requirement: str,
        business_summary: str,
        count: int,
    ) -> list[NewsItem]:
        queries = self._build_queries(section_name, company_name, user_requirement)
        raw_candidates: list[dict] = []
        for query in queries:
            raw_candidates.extend(self.search_backend(query, 12))
        deduped = self._dedup(raw_candidates)
        ranked, rerank_mode = self._rerank_candidates(
            deduped, section_name, company_name, user_requirement, business_summary
        )
        selected = ranked[:count]

        enriched = self.llm_enricher(section_name, company_name, user_requirement, business_summary, selected)
        items = [
            self._to_news_item(item, idx + 1, section_name, company_name, enriched[idx] if idx < len(enriched) else None)
            for idx, item in enumerate(selected)
        ]
        fallback_count = 0
        while len(items) < count:
            fallback_count += 1
            idx = len(items) + 1
            items.append(
                NewsItem(
                    title=f"{section_name}补充动态 {idx}",
                    summary=(
                        f"本月公开信息较少，建议围绕{company_name}在{section_name}方向补充权威来源，"
                        "并结合公司既有业务线进行人工研判。"
                    ),
                    source="ddgs_fallback",
                    score=0.05,
                    highlight_terms=[],
                )
            )

        self.last_run_stats[section_name] = {
            "query_count": len(queries),
            "raw_count": len(raw_candidates),
            "deduped_count": len(deduped),
            "fallback_count": fallback_count,
            "rerank": rerank_mode,
        }
        return items

    @staticmethod
    def _build_queries(section_name: str, company_name: str, user_requirement: str) -> list[str]:
        """
        检索词以行业/市场/政策为主，不以「公司全称 + 板块」起头，减少搜到公司官网通稿、
        领导考察稿等自我宣传信息；公司与板块的关联交给后续重排与 LLM 润色完成。
        """
        _ = company_name  # 保留参数供调用方一致；检索阶段不显式带公司全称
        words = SECTION_QUERIES.get(section_name, [section_name])
        req = user_requirement.strip()
        chunk_a = " ".join(words[:3])
        chunk_b = " ".join(words[1:5]) if len(words) > 1 else words[0]
        queries = [
            f"{chunk_a} 行业 市场 最新",
            f"{chunk_b} 政策 产业链 动态",
            f"{section_name} {words[0]} 投融资 案例",
        ]
        if req:
            queries.append(f"{req} {words[0]} 产业 新闻")
        if section_name == "省企动态":
            queries.append("四川省 省属企业 改革 项目 产业 动态")
        elif section_name == "安全应急":
            queries.append("全国 应急管理 工业安全 装备 行业 动态")
        else:
            queries.append(f"{words[-1]} 行业 趋势 分析")

        seen: set[str] = set()
        out: list[str] = []
        for q in queries:
            q = " ".join(str(q).split())
            if len(q) > 100:
                q = q[:100].rstrip()
            if q and q not in seen:
                seen.add(q)
                out.append(q)
        return out[:6]

    @staticmethod
    def _dedup(items: list[dict]) -> list[dict]:
        seen: set[str] = set()
        result: list[dict] = []
        for item in items:
            key = (item.get("href") or item.get("url") or item.get("title") or "").strip()
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(item)
        return result

    @staticmethod
    def _rank(items: list[dict], company_name: str, user_requirement: str, section_name: str) -> list[dict]:
        requirement = user_requirement.strip()

        def score(item: dict) -> float:
            text = f"{item.get('title', '')} {item.get('body', '')}".lower()
            s = 0.0
            # 公司名在检索结果里很常见，不宜高分否则通稿霸榜；行业词更重要
            if company_name.lower() in text:
                s += 0.35
            if section_name.lower() in text:
                s += 1.2
            if requirement and requirement.lower() in text:
                s += 1.5
            for kw in SECTION_QUERIES.get(section_name, []):
                if kw.lower() in text:
                    s += 0.65
            return s

        return sorted(items, key=score, reverse=True)

    def _rerank_candidates(
        self,
        deduped: list[dict],
        section_name: str,
        company_name: str,
        user_requirement: str,
        business_summary: str,
    ) -> tuple[list[dict], str]:
        if not deduped:
            return [], "heuristic"
        head, tail = deduped[:_MAX_LLM_RERANK_POOL], deduped[_MAX_LLM_RERANK_POOL:]
        rerank_mode = "heuristic"
        if self.api_key.strip() and head:
            try:
                order_raw = self._llm_rerank_order(
                    head, section_name, company_name, user_requirement, business_summary
                )
                ranked_head = self._apply_rerank_order(head, order_raw)
                rerank_mode = "llm"
            except Exception:
                ranked_head = self._rank(head, company_name, user_requirement, section_name)
                rerank_mode = "llm_fallback"
        else:
            ranked_head = self._rank(head, company_name, user_requirement, section_name)
        ranked_tail = (
            self._rank(tail, company_name, user_requirement, section_name) if tail else []
        )
        return ranked_head + ranked_tail, rerank_mode

    def _llm_rerank_order(
        self,
        items: list[dict],
        section_name: str,
        company_name: str,
        user_requirement: str,
        business_summary: str,
    ) -> list[int]:
        blocks: list[dict] = []
        for i, item in enumerate(items, start=1):
            url = (item.get("href") or item.get("url") or "").strip()
            title = (item.get("title") or "").strip()
            body = (item.get("body") or "").strip().replace("\n", " ")
            summary = body[:400] if body else ""
            blocks.append({"id": i, "url": url, "title": title, "summary": summary})
        payload = json.dumps(blocks, ensure_ascii=False)
        biz = (business_summary or "").strip()[:600]
        prompt = (
            f"{_NEWS_RERANK_PROMPT_PREFIX}"
            "你是战投研究员。以下为检索合并后的候选网页，每条含 id、url、title、summary（summary 为正文摘要，可能不完整）。\n"
            f"板块：{section_name}\n"
            f"公司：{company_name}\n"
            f"用户补充：{user_requirement or '无'}\n"
            f"公司业务摘要（仅用于判断与板块的相关度，勿当作独立事实复述）：{biz}\n"
            "任务：按「与板块所涉行业/市场/政策议题的贴合度」从高到低排序；优先权威媒体、研究机构、行业协会、产业链上下游的公开报道。\n"
            "若多条仅为单一公司自我宣传、领导考察、内部会议通稿且缺乏行业与可比信息，应排在后面；"
            "明显无关的官网页脚、纯工商注册信息、招聘首页等应排在最后。\n"
            "请严格只输出一个 JSON 对象，不要使用 Markdown 代码围栏、不要附加说明。格式："
            '{"order":[<id>,...]} ，order 必须恰好包含从 1 到 N 的每个整数各一次（N 为条数）。\n'
            f"候选（N={len(items)}）：\n{payload}"
        )
        raw = self._chat_completion(prompt)
        return self._parse_rerank_order(raw, len(items))

    @staticmethod
    def _parse_rerank_order(content: str, n: int) -> list[int]:
        text = content.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            inner = "\n".join(lines[1:])
            fence = inner.rfind("```")
            if fence != -1:
                inner = inner[:fence]
            text = inner.strip()
        match = re.search(r"\{[\s\S]*\}\s*$", text)
        if not match:
            match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            raise ValueError("rerank response has no JSON object")
        obj = json.loads(match.group(0))
        order = obj.get("order")
        if not isinstance(order, list) or not order:
            raise ValueError("rerank response missing order array")
        cleaned: list[int] = []
        for x in order:
            if isinstance(x, int) and not isinstance(x, bool):
                cleaned.append(x)
            elif isinstance(x, str) and x.strip().isdigit():
                cleaned.append(int(x.strip()))
        if set(cleaned) != set(range(1, n + 1)):
            raise ValueError("rerank order is not a permutation of 1..N")
        return cleaned

    @staticmethod
    def _apply_rerank_order(items: list[dict], order_1based: list[int]) -> list[dict]:
        n = len(items)
        by_id = {i + 1: items[i] for i in range(n)}
        used: set[int] = set()
        out: list[dict] = []
        for oid in order_1based:
            if 1 <= oid <= n and oid not in used:
                out.append(by_id[oid])
                used.add(oid)
        for i in range(1, n + 1):
            if i not in used:
                out.append(by_id[i])
        return out

    @staticmethod
    def _to_news_item(
        item: dict,
        idx: int,
        section_name: str,
        company_name: str,
        enriched: dict | None,
    ) -> NewsItem:
        title = (item.get("title") or "").strip() or f"{section_name}动态 {idx}"
        body = (item.get("body") or "").strip()
        if not body:
            body = f"围绕{company_name}相关公开信息，建议进一步核验原始来源。"
        summary = body.replace("\n", " ").strip()
        source = (item.get("source") or item.get("href") or "ddgs").strip()
        highlight_terms: list[str] = []
        if enriched:
            title = (enriched.get("title") or title).strip()
            summary = (enriched.get("summary") or summary).replace("\n", " ").strip()
            highlight_terms = [
                str(term).strip()
                for term in (enriched.get("highlight_terms") or [])
                if str(term).strip()
            ][:6]
        title = strip_snippet_truncation_markers(title)
        summary = clamp_max_chars(strip_snippet_truncation_markers(summary), MAX_NEWS_SUMMARY_CHARS)
        return NewsItem(
            title=title,
            summary=summary,
            source=source,
            score=1.0,
            highlight_terms=highlight_terms,
        )

    @staticmethod
    def _search_ddgs(query: str, max_results: int) -> list[dict]:
        if DDGS is None:
            return []
        try:
            with DDGS(timeout=3) as client:
                rows = list(client.text(query, region="cn-zh", max_results=max_results))
        except Exception:
            return []
        return [dict(row) for row in rows]

    @staticmethod
    def _sanitize_highlight_terms(terms: object) -> list[str]:
        out: list[str] = []
        for t in terms or []:
            s = str(t).strip()
            if s and s not in out:
                out.append(s)
        return out[:6]

    @classmethod
    def _normalize_enriched_items(cls, raw_items: list[dict], expected_count: int) -> list[dict]:
        by_id: dict[int, dict] = {}
        for it in raw_items:
            try:
                iid = int(it.get("id", 0))
            except (TypeError, ValueError):
                continue
            by_id[iid] = it
        result: list[dict] = []
        for i in range(1, expected_count + 1):
            it = dict(by_id.get(i, {}))
            it["id"] = i
            it["title"] = str(it.get("title", "")).strip()
            it["summary"] = str(it.get("summary", "")).strip()
            it["highlight_terms"] = cls._sanitize_highlight_terms(it.get("highlight_terms"))
            result.append(it)
        return result

    @classmethod
    def _all_items_have_highlight_terms(cls, items: list[dict], minimum: int = 2) -> bool:
        if len(items) < 1:
            return False
        for it in items:
            if len(cls._sanitize_highlight_terms(it.get("highlight_terms"))) < minimum:
                return False
        return True

    def _llm_enrich_section(
        self,
        section_name: str,
        company_name: str,
        user_requirement: str,
        business_summary: str,
        items: list[dict],
    ) -> list[dict]:
        if not self.api_key or not items:
            return []

        payload_items = []
        for idx, item in enumerate(items, start=1):
            payload_items.append(
                {
                    "id": idx,
                    "title": item.get("title", ""),
                    "body": item.get("body", ""),
                    "url": item.get("href") or item.get("url") or "",
                }
            )

        prompt = (
            f"你是战投研究员。请对{section_name}板块检索到的条目做完整总结；"
            "summary 应突出行业、市场、政策或产业链节，用投研视角写，避免写成仅复述该公司自身活动的宣传口径。\n"
            "若原文主要是公司新闻稿，请改写为从产业格局、政策影响、竞品与上下游对标角度的表述，并自然点出与该公司业务的关联。\n"
            f"公司（用于关联，勿把全文写成公司宣传）：{company_name}\n"
            f"公司业务摘要：{business_summary}\n"
            f"用户补充需求：{user_requirement or '无'}\n"
            "输出 JSON，格式：{\"items\":[{\"id\":1,\"title\":\"...\",\"summary\":\"...\",\"highlight_terms\":[\"词1\",\"词2\"]}]}\n"
            "要求：summary使用完整句子表达，不要以省略号或…结尾；"
            f"每条 summary 正文严格不超过{MAX_NEWS_SUMMARY_CHARS}字（含标点），优先精炼；"
            "若输入摘要中含搜索引擎截断（如空格+...），请改写为完整句，不得原样保留截断标记；"
            "不要单独输出审核字段。\n"
            "【highlight_terms 强制规则】每条新闻必须输出 highlight_terms，且为长度 2～6 的数组；"
            "每个短语必须是该条新闻 title、body 或你写的 summary 中出现的投资/产业/政策/项目实体或动作要点（2～8 字为宜）；"
            "禁止输出空数组 []；禁止仅用板块名、公司全称、泛词（如「发展」「重点」「行业」）凑数，至少两个短语须在对应本条正文中可对应或同义出现。"
            f"\n输入新闻：{json.dumps(payload_items, ensure_ascii=False)}"
        )

        try:
            content = self._chat_completion(prompt)
            parsed = json.loads(content)
            raw = list(parsed.get("items", []))
            items_out = self._normalize_enriched_items(raw, len(items))
            if not self._all_items_have_highlight_terms(items_out):
                repair = (
                    "你是战投编辑。下列 JSON 中部分条目的 highlight_terms 不符合要求："
                    "每条必须为 2～6 个非空字符串，且须是该条 title、summary 或对应原文 body 中的关键实体/动作/政策要点（勿用空数组）。\n"
                    "请仅输出修正后的完整 JSON 对象，键为 items，数组长度与 id 1..n 与下列「当前输出」一致，"
                    "可改写 summary 与 title 以与新闻一致，但 highlight_terms 必须由模型根据该条内容重新提炼。\n"
                    f"原始新闻：{json.dumps(payload_items, ensure_ascii=False)}\n"
                    f"当前输出：{json.dumps({'items': items_out}, ensure_ascii=False)}"
                )
                content2 = self._chat_completion(repair)
                parsed2 = json.loads(content2)
                raw2 = list(parsed2.get("items", []))
                items_out = self._normalize_enriched_items(raw2, len(items))
            return items_out
        except Exception:
            return []

    def _chat_completion(self, prompt: str) -> str:
        url = self.base_url.rstrip("/") + "/chat/completions"
        body = augment_chat_completion_for_vendor(
            self.base_url,
            {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": "你是严谨的中文战投分析助手。输出必须是JSON字符串。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
            },
        )
        req = request.Request(
            url,
            method="POST",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        try:
            with request.urlopen(req, timeout=25) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except URLError as exc:
            raise RuntimeError(f"LLM请求失败: {exc}") from exc

        choices = payload.get("choices", [])
        if not choices:
            raise RuntimeError("LLM响应缺少 choices")
        content = choices[0].get("message", {}).get("content", "")
        if not content:
            raise RuntimeError("LLM响应内容为空")
        return content
