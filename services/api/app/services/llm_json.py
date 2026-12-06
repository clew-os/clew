# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""One small call to the local model (Ollama) that must answer in a JSON shape.

Shared by the AI helpers that run inside an API request (complaint pre-fill, customer message,
shift summary). Code owns the facts; the model only suggests values or prose, and a human reviews
before anything is saved or sent. Every failure (off, slow, bad JSON) is `None`, so each caller
falls back to a no-AI path. Report drafting keeps its own call in report_prose.py.
"""

import json
import logging
import re
import threading

import httpx

from app.core.settings import Settings
from app.services.report_prose import CODE  # whole-code pattern shared with the report check

log = logging.getLogger("clew.llm")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
# A 4B model on a laptop answers one request at a time anyway; more callers would only wait.
# A busy model is treated like an absent one, so the caller falls back at once.
_SLOTS = threading.BoundedSemaphore(2)


def chat_json(system: str, user: str, schema: dict, s: Settings, *, num_predict: int = 600) -> dict | None:
    """POST /api/chat with a JSON schema at temperature 0, thinking off. The parsed object or None."""
    if not _SLOTS.acquire(blocking=False):
        log.warning("LLM busy: two calls already running")
        return None
    try:
        res = httpx.post(
            f"{s.llm_base_url.rstrip('/')}/api/chat",
            timeout=s.llm_timeout_s,
            json={
                "model": s.llm_model,
                "stream": False,
                "think": False,
                "keep_alive": "30m",
                "format": schema,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "options": {"temperature": 0, "num_ctx": 4096, "num_predict": num_predict},
            },
        )
        res.raise_for_status()
        answer = json.loads(res.json()["message"]["content"])
    except (httpx.HTTPError, httpx.InvalidURL, KeyError, TypeError, ValueError) as exc:
        log.warning("LLM call failed (%s: %s)", type(exc).__name__, exc)
        return None
    finally:
        _SLOTS.release()
    return answer if isinstance(answer, dict) else None


def unknown_codes(text: str, facts: str) -> set[str]:
    """Codes (incident, lot, batch, shipment) written in `text` that never appear in `facts`."""
    return set(CODE.findall(text)) - set(CODE.findall(facts))


def numbers_in(text: str) -> set[str]:
    """Every number token with separators and leading zeros dropped: '1.200' = '1200', '05' = '5'."""
    return {re.sub(r"[.,]", "", n).lstrip("0") or "0" for n in NUMBER.findall(text)}


def unknown_numbers(text: str, facts: str) -> set[str]:
    """Numbers written in `text` that are not in `facts`."""
    return numbers_in(text) - numbers_in(facts)


COUNT = re.compile(r"(\d+(?:[.,]\d+)*)(?:\s+(\w+))?")
# Numbers spelled out (and percentages) cannot be checked against the facts, so they are refused.
# Left out because they are also everyday words: "một" (the article), "triệu" ("triệu chứng").
NUMBER_WORDS = re.compile(r"\b(?:hai|ba|bốn|năm|sáu|bảy|bẩy|tám|chín|mười|mươi|trăm|nghìn|ngàn|chục)\b|%", re.I)


def counts_in(text: str) -> set[tuple[str, str]]:
    """(number, the word right after it): '3 phiếu nhận' gives ('3', 'phiếu')."""
    return {(re.sub(r"[.,]", "", n).lstrip("0") or "0", w.lower()) for n, w in COUNT.findall(text)}


def unknown_counts(text: str, facts: str) -> set[tuple[str, str]]:
    """Counts in `text` whose number is not written with the same noun in `facts`. Membership alone
    is not enough: '3 sự cố' must not pass because '3 phiếu nhận' is a fact."""
    return counts_in(text) - counts_in(facts)


def number_words(text: str) -> list[str]:
    return NUMBER_WORDS.findall(text)
