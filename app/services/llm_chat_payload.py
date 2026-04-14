"""OpenAI 兼容 Chat Completions 请求体：按供应商追加扩展字段（如禁用深度思考）。"""

from __future__ import annotations

from urllib.parse import urlparse


def augment_chat_completion_for_vendor(base_url: str, body: dict) -> dict:
    """
    返回一份新 dict，在标准字段之外按 Base URL 识别供应商并合并扩展字段。

    当前支持：
    - 火山方舟 / 火山引擎 OpenAPI（域名含 volces.com、volcengine.com）：
      ``thinking: {"type": "disabled"}`` 关闭深度思考（见方舟「深度思考」文档）。

    其它供应商：不修改，避免未知字段导致网关 400。
    后续可在本函数内按 host 增加分支（如 Azure、OpenAI 原生 reasoning 参数等）。
    """
    out = dict(body)
    raw = (base_url or "").strip()
    if not raw:
        return out
    try:
        host = urlparse(raw).netloc.lower()
    except ValueError:
        return out

    if "volces.com" in host or "volcengine.com" in host:
        out["thinking"] = {"type": "disabled"}

    return out
