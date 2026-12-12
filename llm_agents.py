"""Optional temperature-zero LLM adapter and schema-retried extraction."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path
from typing import Any, cast

from pydantic import ValidationError

from schemas import CandidateProfile

ROOT = Path(__file__).resolve().parent


def provider_config():
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic", os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5"), \
            "https://api.anthropic.com/v1/messages", os.environ["ANTHROPIC_API_KEY"]
    if os.getenv("GROQ_API_KEY"):
        return "openai", os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"), \
            "https://api.groq.com/openai/v1/chat/completions", os.environ["GROQ_API_KEY"]
    if os.getenv("GEMINI_API_KEY"):
        return "openai", os.getenv("GEMINI_MODEL", "gemini-2.0-flash"), \
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", os.environ["GEMINI_API_KEY"]
    if os.getenv("OPENAI_API_KEY"):
        return "openai", os.getenv("OPENAI_MODEL", "gpt-4o-mini"), \
            os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1/chat/completions"), os.environ["OPENAI_API_KEY"]
    return None


def llm_available() -> bool:
    return provider_config() is not None


def call_llm(prompt: str, max_tokens: int = 1800) -> str:
    config = provider_config()
    if config is None:
        raise RuntimeError("No LLM key configured. Set ANTHROPIC_API_KEY, GROQ_API_KEY, GEMINI_API_KEY, or OPENAI_API_KEY.")
    kind, model, url, key = config
    body = {"model": model, "max_tokens": max_tokens, "temperature": 0, "messages": [{"role": "user", "content": prompt}]}
    if kind == "anthropic":
        headers = {"x-api-key": key, "anthropic-version": os.getenv("ANTHROPIC_VERSION", "2023-06-01")}
    else:
        body["seed"] = int(os.getenv("LLM_SEED", "17"))
        headers = {"authorization": f"Bearer {key}"}
    headers["content-type"] = "application/json"
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=90) as response:
        data = json.loads(response.read().decode("utf-8"))
    if kind == "anthropic":
        return "".join(part.get("text", "") for part in data.get("content", []) if part.get("type") == "text")
    return data["choices"][0]["message"]["content"]


def _json_object(text: str):
    cleaned = re.sub(r"\A```(?:json)?\s*|\s*```\Z", "", text.strip(), flags=re.I)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        raise ValueError("LLM response did not contain a JSON object")
    return json.loads(cleaned[start:end + 1])


def extraction_prompt(resume_text: str, correction: str = "") -> str:
    template = (ROOT / "prompts" / "extraction.md").read_text(encoding="utf-8")
    return template.replace("{{VALIDATION_ERROR}}", correction or "None").replace("{{RESUME_TEXT}}", resume_text)


def validate_extraction_response(response: str, resume_text: str, source: str, validate_grounding):
    data = _json_object(response)
    data.setdefault("candidate_id", Path(source).stem)
    data.setdefault("source_file", Path(source).name)
    profile = CandidateProfile.model_validate(data)
    validate_grounding(profile, resume_text)
    return profile


def extract_with_retry(resume_text: str, source: str, llm_call, validate_grounding,
                       first_response: str | None = None):
    last_error = None
    for attempt in range(2):
        response = first_response if attempt == 0 and first_response is not None else llm_call(
            extraction_prompt(resume_text, str(last_error) if last_error else "None"), 3000
        )
        try:
            return validate_extraction_response(response, resume_text, source, validate_grounding)
        except (ValueError, ValidationError, TypeError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt == 1:
                raise ValueError(f"LLM extraction failed schema/grounding validation after retry: {exc}") from exc
    raise AssertionError("unreachable")


def call_anthropic_batch(prompts: dict[str, str], model: str | None = None,
                         max_tokens: int = 3000, timeout_seconds: int = 1800) -> dict[str, str]:
    """Submit an extraction batch and return text responses keyed by custom_id."""
    try:
        import anthropic
        from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
        from anthropic.types.messages.batch_create_params import Request
    except ImportError as exc:
        raise RuntimeError("Anthropic batch mode requires the anthropic SDK; install requirements.txt") from exc
    config = provider_config()
    if not config or config[0] != "anthropic":
        raise RuntimeError("Set ANTHROPIC_API_KEY in .env or the environment before using --anthropic-batch")
    client = anthropic.Anthropic()
    model_id = model or os.getenv("ANTHROPIC_BATCH_MODEL", "claude-haiku-5-5")
    requests = [
        Request(
            custom_id=custom_id,
            params=cast(MessageCreateParamsNonStreaming, {
                "model": model_id,
                "max_tokens": max_tokens,
                "temperature": 0,
                "messages": [{"role": "user", "content": prompt}],
            }),
        )
        for custom_id, prompt in prompts.items()
    ]
    batch = client.messages.batches.create(requests=requests)
    deadline = time.monotonic() + timeout_seconds
    while batch.processing_status != "ended":
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Anthropic message batch {batch.id} did not finish within {timeout_seconds} seconds")
        time.sleep(2)
        batch = client.messages.batches.retrieve(batch.id)
    results = {}
    for item in client.messages.batches.results(batch.id):
        if item.result.type != "succeeded":
            error = getattr(item.result, "error", None)
            raise RuntimeError(f"Anthropic batch request {item.custom_id} failed: {error}")
        results[item.custom_id] = "".join(
            block.text for block in item.result.message.content if getattr(block, "type", None) == "text"
        )
    missing = set(prompts) - set(results)
    if missing:
        raise RuntimeError(f"Anthropic batch omitted results for: {', '.join(sorted(missing))}")
    return results
