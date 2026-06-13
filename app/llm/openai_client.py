"""Azure OpenAI Responses API client.

Built against the endpoint and API version the user provided:
  https://<resource>.openai.azure.com/openai/responses?api-version=2025-04-01

Uses raw HTTP via urllib so we do not need to lock the openai SDK version. The
Responses API is plain JSON.
"""
from __future__ import annotations

import json
import logging
import re
import ssl
import urllib.error
import urllib.request
from typing import Any

from app.llm.base import AnswerRequest, AnswerResult
from app.llm.prompts import SYSTEM_PROMPT, build_user_prompt

logger = logging.getLogger("app.llm.azure_openai")

_TAG_RE = re.compile(r"\[(S\d+)\]")
_TIMEOUT_SECONDS = 30
_SSL_CONTEXT = ssl.create_default_context()


class LLMProviderError(RuntimeError):
    """Raised when the upstream LLM call fails."""


class AzureOpenAIResponsesClient:
    name = "azure_openai"

    def __init__(self, endpoint: str, api_key: str, model: str) -> None:
        if not endpoint:
            raise ValueError("AZURE_OPENAI_ENDPOINT is required")
        if not api_key:
            raise ValueError("AZURE_OPENAI_API_KEY is required")
        if not model:
            raise ValueError("AZURE_OPENAI_MODEL is required")
        self._endpoint = endpoint
        self._api_key = api_key
        self._model = model

    def _payload(self, request: AnswerRequest) -> dict[str, Any]:
        user_prompt = build_user_prompt(request)
        return {
            "model": self._model,
            "input": [
                {
                    "role": "system",
                    "content": [{"type": "input_text", "text": SYSTEM_PROMPT}],
                },
                {
                    "role": "user",
                    "content": [{"type": "input_text", "text": user_prompt}],
                },
            ],
            "max_output_tokens": 600,
        }

    @staticmethod
    def _extract_text(body: dict[str, Any]) -> str:
        # Prefer the convenience field if the API surfaces it.
        if isinstance(body.get("output_text"), str):
            return body["output_text"]
        # Walk the structured output array.
        parts: list[str] = []
        for item in body.get("output", []) or []:
            if not isinstance(item, dict):
                continue
            for content in item.get("content", []) or []:
                if not isinstance(content, dict):
                    continue
                text = content.get("text")
                if isinstance(text, str):
                    parts.append(text)
                elif isinstance(text, dict):
                    value = text.get("value")
                    if isinstance(value, str):
                        parts.append(value)
        return "\n".join(parts).strip()

    def generate(self, request: AnswerRequest) -> AnswerResult:
        if not request.contexts:
            text = "The textbook does not cover this."
            return AnswerResult(answer=text, cited_tags=[], raw_text=text)

        payload = json.dumps(self._payload(request)).encode("utf-8")
        req = urllib.request.Request(
            self._endpoint,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "api-key": self._api_key,
            },
        )
        try:
            with urllib.request.urlopen(
                req, timeout=_TIMEOUT_SECONDS, context=_SSL_CONTEXT
            ) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            logger.error("azure_openai_http_error status=%s", exc.code)
            raise LLMProviderError(f"upstream HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            logger.error("azure_openai_network_error")
            raise LLMProviderError("upstream network error") from exc
        except json.JSONDecodeError as exc:
            logger.error("azure_openai_decode_error")
            raise LLMProviderError("upstream returned non-JSON") from exc

        text = self._extract_text(body)
        if not text:
            raise LLMProviderError("upstream returned empty content")

        cited = _TAG_RE.findall(text)
        return AnswerResult(answer=text, cited_tags=cited, raw_text=text)
