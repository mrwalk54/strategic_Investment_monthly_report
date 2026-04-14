from __future__ import annotations

import json
import re
from pathlib import Path
from urllib import request
from urllib.error import URLError

from app.storage.settings_store import AppSettings
from app.services.business_profile_infer import INFER_MODE_ATTACHMENTS_ONLY, INFER_MODE_MIXED, INFER_MODE_NETWORK_ONLY
from app.services.document_text_extraction import combine_attachment_texts
from app.services.llm_chat_payload import augment_chat_completion_for_vendor
from app.services.news_pipeline_service import NewsPipelineService
from app.services.text_limits import enforce_strategic_interpretation_points

# 业务推测 DDGS 池：大模型重排（与新闻板块解析协议一致）
_BUSINESS_DDGS_RERANK_PREFIX = "[BUSINESS_DDGS_RERANK_ONLY]\n"
_MAX_DDGS_RERANK_POOL = 20
# 推测/重排单次 chat：提示词可能含多源摘要与附件摘录，读响应易超过默认 25s
_BUSINESS_LLM_READ_TIMEOUT_SEC = 120

# 业务推测：约束模型勿输出工商登记/页脚噪声，并引导其写投资与业务动作
_BUSINESS_INFER_RULES = (
    "写作禁区：禁止复述或汇总注册资本、注册地址、成立年份、法人代表等纯工商登记信息；"
    "禁止输出 ICP 备案号、Copyright/ALL RIGHTS RESERVED 等页脚声明；"
    "禁止拼接纯英文新闻站点标题日期碎片。\n"
    "写作重点：总结「近期实际在做的业务与投向」（行业/赛道、基金与并购、战略合作、重点项目落地、资本运作动作）；"
    "若有效信息不足，先用一句话说明不足，再仅据能上屏的证据做克制推断，禁止编造。\n"
    "若分多行或使用中文分号（；）分点阐述，每点不超过20字（含标点）；不分点时可一段完整表述。\n"
)


class CompanyContextService:
    def __init__(self) -> None:
        self._ddgs_search = NewsPipelineService._search_ddgs

    def build_context(self, company_name: str, user_requirement: str, settings: AppSettings) -> dict:
        cached_summary = settings.business_profiles.get(company_name, "").strip()
        if cached_summary:
            summary, sources = cached_summary, []
        else:
            summary, sources = self._build_summary_from_ddgs(company_name, user_requirement, settings)

        key_topics = self._extract_topics(summary, user_requirement)
        return {
            "company_name": company_name,
            "company_name_en": "",
            "business_summary": summary,
            "key_topics": key_topics,
            "sources": sources,
        }

    def infer_business_profile(
        self,
        company_name: str,
        user_requirement: str,
        settings: AppSettings,
        *,
        mode: str = INFER_MODE_NETWORK_ONLY,
        attachment_paths: list[str] | None = None,
    ) -> tuple[str, list[dict]]:
        paths = [Path(p) for p in (attachment_paths or []) if str(p).strip()]
        paths = [p for p in paths if p.is_file()]

        if mode == INFER_MODE_ATTACHMENTS_ONLY:
            if not paths:
                return "当前为「仅上传附件」模式，请先添加 PDF / DOCX / TXT 附件。", []
            return self._infer_from_attachments_only(company_name, user_requirement, settings, paths)

        if mode == INFER_MODE_MIXED:
            return self._infer_mixed(company_name, user_requirement, settings, paths)

        return self._infer_network_only(company_name, user_requirement, settings)

    def _infer_network_only(self, company_name: str, user_requirement: str, settings: AppSettings) -> tuple[str, list[dict]]:
        summary, sources = self._build_summary_from_ddgs(company_name, user_requirement, settings)
        if not sources:
            return summary, sources
        if not settings.api_key.strip():
            return summary, sources

        source_payload = json.dumps(sources, ensure_ascii=False)
        prompt = (
            "你是战投研究员，请结合公开来源信息推测公司业务画像。\n"
            f"公司：{company_name}\n"
            f"用户补充需求：{user_requirement or '无'}\n"
            "下列 JSON 为检索到的若干条网页条目（字段 title/url/snippet；snippet 为摘要片段，可能含官网页脚噪声，请自行辨别）。\n"
            f"{source_payload}\n"
            "下列「程序拼接摘要」仅为检索条文的机械串接，常含公司简介或页脚噪声，不得照抄或复读。\n"
            f"{summary}\n"
            f"{_BUSINESS_INFER_RULES}"
            "输出要求：1）一段完整中文总结；2）突出主营业务、投资方向与协同机会，避免百科式工商信息罗列；"
            "3）不要以省略号结尾；4）若分多行或分号分点，每点不超过20字（含标点）。"
        )
        try:
            llm_summary = self._chat_completion(prompt, settings).strip()
            if llm_summary:
                return enforce_strategic_interpretation_points(llm_summary), sources
        except Exception as exc:
            detail = self._sanitize_llm_error_detail(exc)
            return (
                self._with_llm_fallback_notice(
                    summary,
                    f"大模型调用失败。原因：{detail}（请核对 Base URL、模型名、API Key 与网络。）",
                ),
                sources,
            )
        return self._with_llm_fallback_notice(summary, "大模型返回为空，请重试。"), sources

    def _infer_from_attachments_only(
        self,
        company_name: str,
        user_requirement: str,
        settings: AppSettings,
        paths: list[Path],
    ) -> tuple[str, list[dict]]:
        if not settings.api_key.strip():
            return "请先配置 API Key 后再根据附件推测。", []
        combined = combine_attachment_texts(paths)
        if not combined.strip():
            return "附件中未能提取到有效文字，请检查文件是否加密或格式异常。", []
        prompt = (
            "你是战投研究员。请仅根据用户上传的资料总结该公司近期主营业务与投资方向，并指出与产业协同相关的机会。\n"
            f"公司：{company_name}\n"
            f"用户补充需求：{user_requirement or '无'}\n"
            f"用户上传资料全文：\n{combined}\n"
            f"{_BUSINESS_INFER_RULES}"
            "输出要求：1）一段完整中文总结；2）不要编造资料中未出现的事实；"
            "若资料仅为工商登记或官网页脚，请明确说明信息不足；3）不要以省略号结尾；"
            "4）若分多行或分号分点，每点不超过20字（含标点）。"
        )
        try:
            llm_summary = self._chat_completion(prompt, settings).strip()
            if llm_summary:
                sources = [{"title": p.name, "url": p.resolve().as_uri()} for p in paths]
                return enforce_strategic_interpretation_points(llm_summary), sources
        except Exception as exc:
            detail = self._sanitize_llm_error_detail(exc)
            return f"根据附件调用模型总结失败。原因：{detail}（请核对 Base URL、模型名、API Key 与网络。）", []
        return "根据附件调用模型总结失败：大模型返回为空。", []

    def _infer_mixed(
        self,
        company_name: str,
        user_requirement: str,
        settings: AppSettings,
        paths: list[Path],
    ) -> tuple[str, list[dict]]:
        ddgs_summary, sources = self._build_summary_from_ddgs(company_name, user_requirement, settings)
        attachment_block = ""
        if paths:
            attachment_block = combine_attachment_texts(paths)
        if not settings.api_key.strip():
            if attachment_block:
                return ddgs_summary + "\n\n[未配置 API Key，无法融合附件与网络信息进行深度总结。]", sources
            return ddgs_summary, sources

        source_payload = json.dumps(sources, ensure_ascii=False)
        prompt = (
            "你是战投研究员。请综合「网络公开检索摘要」与「用户上传资料」推测该公司近期业务画像。\n"
            f"公司：{company_name}\n"
            f"用户补充需求：{user_requirement or '无'}\n"
            f"网络公开检索摘要与来源：{source_payload}\n"
            f"网络拼接摘要（供对照）：{ddgs_summary}\n"
        )
        if attachment_block.strip():
            prompt += f"用户上传资料：\n{attachment_block}\n"
        else:
            prompt += "用户上传资料：无\n"
        prompt += (
            f"{_BUSINESS_INFER_RULES}"
            "输出要求：1）一段完整中文总结；2）优先采信上传资料中的表述，网络信息作补充；"
            "3）不要以省略号结尾；4）若分多行或分号分点，每点不超过20字（含标点）。"
        )
        try:
            llm_summary = self._chat_completion(prompt, settings).strip()
            if llm_summary:
                extra = [{"title": p.name, "url": p.resolve().as_uri()} for p in paths]
                return enforce_strategic_interpretation_points(llm_summary), sources + extra
        except Exception as exc:
            detail = self._sanitize_llm_error_detail(exc)
            return (
                self._with_llm_fallback_notice(
                    ddgs_summary,
                    f"大模型调用失败。原因：{detail}（请核对 Base URL、模型名、API Key 与网络。）",
                ),
                sources,
            )
        return self._with_llm_fallback_notice(ddgs_summary, "大模型返回为空，请重试。"), sources

    _DDGS_MAX_ITEMS = 8
    _DDGS_SNIPPET_FOR_UI = 110
    _DDGS_SNIPPET_FOR_MODEL = 380

    def _build_summary_from_ddgs(
        self,
        company_name: str,
        user_requirement: str,
        settings: AppSettings | None = None,
    ) -> tuple[str, list[dict]]:
        requirement = user_requirement.strip()
        queries = [
            f"{company_name} 产业布局 主营业务",
            f"{company_name} 投资基金 并购",
            f"{company_name} 战略合作 项目投资",
            f"{company_name} 近期投资 动向",
        ]
        if requirement:
            queries.append(f"{company_name} {requirement}")

        raw: list[dict] = []
        for query in queries:
            raw.extend(self._ddgs_search(query, 8))

        if not raw:
            return (
                f"{company_name}相关公开信息较少，建议补充官方公告、新闻稿和产业数据库后再生成正式月报。",
                [],
            )

        deduped: list[dict] = []
        seen: set[str] = set()
        for item in raw:
            url = (item.get("href") or item.get("url") or "").strip()
            if not url or url in seen:
                continue
            seen.add(url)
            deduped.append(item)
            if len(deduped) >= _MAX_DDGS_RERANK_POOL:
                break

        ordered = deduped
        if settings is not None and settings.api_key.strip():
            try:
                order = self._llm_rerank_business_ddgs(deduped, company_name, user_requirement, settings)
                ordered = NewsPipelineService._apply_rerank_order(deduped, order)
            except Exception:
                ordered = deduped

        snippets: list[str] = []
        refs: list[dict] = []
        for item in ordered[: self._DDGS_MAX_ITEMS]:
            title = (item.get("title") or "").strip()
            body = (item.get("body") or "").strip()
            url = (item.get("href") or item.get("url") or "").strip()
            normalized = body.replace("\n", " ").strip()
            snippet_for_model = normalized[: self._DDGS_SNIPPET_FOR_MODEL] if normalized else ""
            display = (
                snippet_for_model[: self._DDGS_SNIPPET_FOR_UI]
                if snippet_for_model
                else (title[: self._DDGS_SNIPPET_FOR_UI] if title else url[: self._DDGS_SNIPPET_FOR_UI])
            )
            if display.strip():
                snippets.append(display.strip())
            refs.append({"title": title, "url": url, "snippet": snippet_for_model})

        if not snippets:
            snippets = [(r.get("title") or r.get("url") or "（无摘要）")[: self._DDGS_SNIPPET_FOR_UI] for r in refs]

        summary = f"{company_name}本月公开信息显示：" + "；".join(snippets) + "。"
        return summary, refs

    def _llm_rerank_business_ddgs(
        self,
        items: list[dict],
        company_name: str,
        user_requirement: str,
        settings: AppSettings,
    ) -> list[int]:
        blocks: list[dict] = []
        for i, item in enumerate(items, start=1):
            url = (item.get("href") or item.get("url") or "").strip()
            title = (item.get("title") or "").strip()
            body = (item.get("body") or "").strip().replace("\n", " ")
            summary = body[:400] if body else ""
            blocks.append({"id": i, "url": url, "title": title, "summary": summary})
        payload = json.dumps(blocks, ensure_ascii=False)
        prompt = (
            f"{_BUSINESS_DDGS_RERANK_PREFIX}"
            "你是战投研究员。以下为公开检索合并后的候选网页，用于「推测该公司近期主营业务与投资方向」。\n"
            f"公司：{company_name}\n"
            f"用户补充：{user_requirement or '无'}\n"
            "每条含 id、url、title、summary（summary 为检索摘要片段，可能含官网页脚噪声）。\n"
            "任务：仅按「与近期业务与投资动向的贴合程度」从高到低排序全部条目；"
            "明显无关的工商注册页、招聘首页、纯页脚备案等应排在后面。\n"
            "请严格只输出一个 JSON 对象，不要使用 Markdown 代码围栏。格式："
            '{"order":[<id>,...]} ，order 必须恰好包含从 1 到 N 的每个整数各一次（N 为条数）。\n'
            f"候选（N={len(items)}）：\n{payload}"
        )
        raw = self._chat_completion(prompt, settings)
        return NewsPipelineService._parse_rerank_order(raw, len(items))

    @staticmethod
    def _with_llm_fallback_notice(summary: str, reason: str) -> str:
        return f"{summary}\n\n[提示] {reason} 以上为检索原文摘要，未由模型改写。"

    @staticmethod
    def _sanitize_llm_error_detail(exc: BaseException) -> str:
        """供界面展示的一行错误说明，脱敏常见令牌片段。"""
        msg = (str(exc).strip() or type(exc).__name__).replace("\r", " ").replace("\n", " ")
        msg = re.sub(r"(?i)Bearer\s+[\w\-_.]+", "Bearer ***", msg)
        msg = re.sub(r"(?i)\bsk-[a-zA-Z0-9]{8,}\b", "sk-***", msg)
        if re.search(r"timed?\s*out|timeout|read operation timed", msg, re.I):
            msg += (
                " 常见原因：单次请求体较大（检索摘要+附件）、上游推理慢或网络不稳导致读响应超时；"
                "可稍后重试、删减附件或缩短补充说明。"
            )
        if len(msg) > 400:
            msg = msg[:397] + "..."
        return msg

    @staticmethod
    def _chat_completion(prompt: str, settings: AppSettings) -> str:
        url = settings.base_url.rstrip("/") + "/chat/completions"
        body = augment_chat_completion_for_vendor(
            settings.base_url,
            {
                "model": settings.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "你是严谨的中文产业研究助手，擅长从含噪声的公开检索摘要中抽取投资布局、业务动向与协同机会。",
                    },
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
                "Authorization": f"Bearer {settings.api_key}",
            },
        )
        try:
            with request.urlopen(req, timeout=_BUSINESS_LLM_READ_TIMEOUT_SEC) as resp:
                raw_bytes = resp.read()
                http_code = resp.getcode()
        except URLError as exc:
            raise RuntimeError(f"LLM请求失败: {exc}") from exc

        try:
            payload = json.loads(raw_bytes.decode("utf-8"))
        except json.JSONDecodeError as exc:
            preview = raw_bytes[:200].decode("utf-8", errors="replace")
            raise RuntimeError(
                f"LLM返回体无法解析为JSON（HTTP {http_code}）。开头片段: {preview!r}"
            ) from exc

        if not isinstance(payload, dict):
            raise RuntimeError(f"LLM返回JSON类型异常: {type(payload).__name__}")

        choices = payload.get("choices", [])
        if not choices:
            err = payload.get("error")
            hint = ""
            if isinstance(err, dict):
                hint = (err.get("message") or err.get("type") or "").strip()
            if hint:
                raise RuntimeError(f"LLM接口错误: {hint[:400]}")
            raise RuntimeError("LLM响应缺少 choices 字段（且未返回 error.message）")
        content = choices[0].get("message", {}).get("content", "")
        if not content:
            raise RuntimeError("LLM响应 choices[0].message.content 为空")
        return content

    @staticmethod
    def _extract_topics(summary: str, user_requirement: str) -> list[str]:
        candidates = ["低空经济", "人工智能", "并购基金", "数字化", "高端制造", "农业经营"]
        topics = [item for item in candidates if item in summary]
        if user_requirement.strip():
            topics.append(user_requirement.strip())
        if not topics:
            topics = ["产业投资", "战略协同"]
        return topics[:4]
