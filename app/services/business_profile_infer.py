from __future__ import annotations

INFER_MODE_NETWORK_ONLY = "network_only"
INFER_MODE_ATTACHMENTS_ONLY = "attachments_only"
INFER_MODE_MIXED = "mixed"

INFER_MODE_LABELS: dict[str, str] = {
    INFER_MODE_NETWORK_ONLY: "仅网络搜索",
    INFER_MODE_ATTACHMENTS_ONLY: "仅上传附件",
    INFER_MODE_MIXED: "混合（网络+附件）",
}

ALL_INFER_MODES = (INFER_MODE_NETWORK_ONLY, INFER_MODE_ATTACHMENTS_ONLY, INFER_MODE_MIXED)


def normalize_infer_mode(mode: str | None) -> str:
    if mode in ALL_INFER_MODES:
        return mode
    return INFER_MODE_MIXED
