"""Thin Claude wrapper. Every caller must handle LLMUnavailable / exceptions and fall back to templates."""
import base64
import json
import re

from .config import settings


class LLMUnavailable(Exception):
    pass


_client = None


def available() -> bool:
    return bool(settings.ANTHROPIC_API_KEY)


def _get_client():
    global _client
    if not available():
        raise LLMUnavailable("ANTHROPIC_API_KEY is not set")
    if _client is None:
        import anthropic

        _client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, timeout=60.0, max_retries=2)
    return _client


def _text(msg) -> str:
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


def complete(system: str, user: str, model: str = None, max_tokens: int = 3000) -> str:
    msg = _get_client().messages.create(
        model=model or settings.ANTHROPIC_MODEL, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": user}],
    )
    return _text(msg)


def parse_json(text: str):
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    starts = [i for i in (t.find("{"), t.find("[")) if i != -1]
    if not starts:
        raise ValueError("no JSON in model output")
    start = min(starts)
    end = max(t.rfind("}"), t.rfind("]"))
    return json.loads(t[start:end + 1])


def complete_json(system: str, user: str, model: str = None, max_tokens: int = 3000):
    return parse_json(complete(system, user, model, max_tokens))


def complete_with_file(system: str, user: str, data: bytes, media_type: str, model: str = None, max_tokens: int = 1500) -> str:
    kind = "document" if media_type == "application/pdf" else "image"
    block = {"type": kind, "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(data).decode()}}
    msg = _get_client().messages.create(
        model=model or settings.ANTHROPIC_EXTRACT_MODEL, max_tokens=max_tokens, system=system,
        messages=[{"role": "user", "content": [block, {"type": "text", "text": user}]}],
    )
    return _text(msg)
