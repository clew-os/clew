# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""The shared local-model call: any failure is None; the checks for codes and numbers."""

import json

import httpx
import pytest

from app.core.settings import get_settings
from app.services import llm_json

SCHEMA = {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}


def fake_ollama(monkeypatch, content: str, seen: list | None = None, status: int = 200) -> None:
    def post(url, json=None, timeout=None):  # `json` is the keyword httpx.post takes
        if seen is not None:
            seen.append({"url": url, "timeout": timeout, "body": json})
        return httpx.Response(status, json={"message": {"content": content}}, request=httpx.Request("POST", url))

    monkeypatch.setattr(llm_json.httpx, "post", post)


def test_returns_parsed_object_and_sends_the_fixed_options(monkeypatch):
    seen: list = []
    fake_ollama(monkeypatch, json.dumps({"a": "x"}), seen)
    s = get_settings()
    assert llm_json.chat_json("sys", "user", SCHEMA, s) == {"a": "x"}
    body = seen[0]["body"]
    assert body["format"] == SCHEMA and body["think"] is False and body["stream"] is False
    assert body["options"]["temperature"] == 0
    assert body["model"] == s.llm_model and seen[0]["timeout"] == s.llm_timeout_s
    assert [m["role"] for m in body["messages"]] == ["system", "user"]


@pytest.mark.parametrize("content", ["not json", "[1, 2]", '"text"', ""])
def test_bad_answers_are_none(monkeypatch, content):
    fake_ollama(monkeypatch, content)
    assert llm_json.chat_json("s", "u", SCHEMA, get_settings()) is None


def test_http_error_status_is_none(monkeypatch):
    fake_ollama(monkeypatch, "{}", status=500)
    assert llm_json.chat_json("s", "u", SCHEMA, get_settings()) is None


@pytest.mark.parametrize("exc", [httpx.ConnectError("down"), httpx.ReadTimeout("slow")])
def test_unreachable_or_slow_is_none(monkeypatch, exc):
    def post(*_a, **_k):
        raise exc

    monkeypatch.setattr(llm_json.httpx, "post", post)
    assert llm_json.chat_json("s", "u", SCHEMA, get_settings()) is None


def test_missing_message_key_is_none(monkeypatch):
    monkeypatch.setattr(
        llm_json.httpx, "post", lambda url, **_k: httpx.Response(200, json={}, request=httpx.Request("POST", url))
    )
    assert llm_json.chat_json("s", "u", SCHEMA, get_settings()) is None


def test_unknown_codes():
    facts = "Sự cố INC-001, chuyến SHP-1."
    assert llm_json.unknown_codes("INC-001 và SHP-1", facts) == set()
    assert llm_json.unknown_codes("INC-001 và LOT-9", facts) == {"LOT-9"}


def test_numbers_ignore_separators_and_leading_zeros():
    assert llm_json.numbers_in("1.200 suất, 05 mẻ, 3,5 kg") == {"1200", "5", "35"}
    assert llm_json.unknown_numbers("có 3 mẻ và 7 lô", "3 mẻ") == {"7"}
    assert llm_json.unknown_numbers("không có", "0 lần") == set()


def test_counts_must_keep_their_noun():
    facts = "3 phiếu nhận, 0 sự cố mở mới, 1200 lô"
    assert llm_json.unknown_counts("Nhận 3 phiếu và 1.200 lô", facts) == set()
    assert llm_json.unknown_counts("Có 3 sự cố", facts) == {("3", "sự")}


def test_number_words_and_percent_are_found_but_not_everyday_words():
    assert llm_json.number_words("hai mươi học sinh, tăng 5%") == ["hai", "mươi", "%"]
    assert llm_json.number_words("một sự cố, có triệu chứng, bữa trưa") == []
