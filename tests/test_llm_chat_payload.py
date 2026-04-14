from app.services.llm_chat_payload import augment_chat_completion_for_vendor


def test_volcengine_ark_adds_thinking_disabled():
    base = "https://ark.cn-beijing.volces.com/api/v3"
    body = augment_chat_completion_for_vendor(
        base,
        {"model": "doubao-1-5-pro-32k-250115", "messages": [], "temperature": 0.2},
    )
    assert body["thinking"] == {"type": "disabled"}


def test_openai_compatible_host_unchanged():
    body = augment_chat_completion_for_vendor(
        "https://api.openai.com/v1",
        {"model": "gpt-4o-mini", "messages": [], "temperature": 0.2},
    )
    assert "thinking" not in body


def test_augment_does_not_mutate_input():
    original = {"model": "m", "messages": []}
    out = augment_chat_completion_for_vendor("https://ark.cn-beijing.volces.com/api/v3", original)
    assert "thinking" not in original
    assert "thinking" in out
