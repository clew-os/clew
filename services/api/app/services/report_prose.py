# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""The only part of an incident report a language model writes: the summary and suggested follow-ups.

- The model gets plain Vietnamese statements built from the facts, with every shipment state spelled
  out. Customer free text is never sent; the only free text left is the incident title QA typed.
- It must answer in a fixed JSON shape (Ollama structured output) at temperature 0, so the same
  incident gives the same text.
- Any code it writes (incident, lot, batch, shipment) must appear in the statements; otherwise the
  answer is rejected and the caller falls back to the template.
"""

import hashlib
import json
import re

import httpx

from app.core.canonical_json import canonical_json
from app.core.settings import Settings

SYSTEM_PROMPT = (
    "Bạn viết hai phần cho bản nháp báo cáo sự cố an toàn thực phẩm gửi bộ phận QA, bằng tiếng Việt. "
    "Chỉ dùng thông tin trong DỮ KIỆN, giữ đúng trạng thái từng chuyến xe; "
    "không thêm số liệu, mã, biện pháp hay sự việc nào khác. "
    "Không kết luận nguyên nhân, không nêu tên nhà cung cấp, không đưa khuyến nghị y tế. "
    "tom_tat: 2-3 câu. viec_qa_can_bo_sung: 2-4 việc QA cần làm tiếp để xác minh, mỗi việc một câu."
)
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "tom_tat": {"type": "string"},
        "viec_qa_can_bo_sung": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["tom_tat", "viec_qa_can_bo_sung"],
}
# Whole codes, lowercase meal slot included: INC-001, LOT-20261203-XUONG-LON, SHP-20261205-lunch-DP-A.
CODE = re.compile(r"\b[A-Z][A-Z0-9]*(?:-[A-Za-z0-9]+)+\b")
MAX_SUMMARY, MAX_ITEM, MAX_ITEMS = 700, 300, 4

STATUS_VI = {"open": "đang điều tra", "contained": "đã khoanh vùng", "closed": "đã đóng"}
MEAL_VI = {"breakfast": "bữa sáng", "lunch": "bữa trưa", "dinner": "bữa tối"}
TARGET_VI = {"batch": "mẻ", "lot": "lô", "supplier": "nhà cung cấp"}


class ProseUnavailable(Exception):
    """No usable answer from the model: unreachable, slow, malformed, or naming unknown codes."""


def statements(facts: dict) -> str:
    i, complaints = facts["incident"], facts["complaints"]
    held, recalled = facts["shipments_held"], facts["shipments_recalled"]
    disposed = facts.get("shipments_disposed", [])
    by_type: dict[str, list[str]] = {}  # counted per kind, so the model never has to count
    for x in facts["locked"]:
        if x["active"]:
            by_type.setdefault(x["type"], []).append(x["label"])
    locked = "; ".join(f"{len(v)} {TARGET_VI.get(t, t)} ({' | '.join(v)})" for t, v in by_type.items())
    # Each state is one positive phrase with no "chưa" in it: "CHƯA XUẤT bị giữ" came back as "chưa bị giữ".
    # An empty list gets its own negative sentence: "0 chuyến ... đã gửi thu hồi" reads as "recalls were sent".
    lines = [
        f"Sự cố {i['code']}: {i['title']}. Trạng thái: {STATUS_VI.get(i['status'], i['status'])}.",
        (
            f"Có {len(complaints)} phản ánh, tổng {sum(c['affected_count'] for c in complaints)} người có triệu chứng:"
            if complaints
            else "Chưa có phản ánh nào gắn với sự cố."
        ),
        *[
            f"- {c['point']}, {MEAL_VI.get(c['meal_slot'], c['meal_slot'])} ngày {c['service_date']}: "
            f"{c['affected_count']} người."
            for c in complaints
        ],
        (
            f"Đang khóa (không được dùng, không được xuất): {locked}."
            if locked
            else "Chưa khóa nguyên liệu, mẻ hay nhà cung cấp nào."
        ),
        (
            f"{len(held)} chuyến xe ĐANG BỊ GIỮ tại bếp, không được chở đi: {', '.join(held)}."
            if held
            else "Không có chuyến xe nào đang bị giữ."
        ),
        *(
            [f"{len(disposed)} chuyến xe ĐÃ BỊ HỦY tại bếp, không được chở đi: {', '.join(disposed)}."]
            if disposed
            else []
        ),
        (
            f"{len(recalled)} chuyến ĐÃ GIAO trước khi khóa; đã gửi thông báo thu hồi: {', '.join(recalled)}."
            if recalled
            else "Không có chuyến đã giao nào cần thu hồi, không gửi thông báo thu hồi nào."
        ),
    ]
    return "\n".join(lines)


def user_prompt(facts: dict) -> str:
    return "DỮ KIỆN:\n" + statements(facts)


def prompt_sha256(facts: dict) -> str:
    return hashlib.sha256(canonical_json({"system": SYSTEM_PROMPT, "user": user_prompt(facts)}).encode()).hexdigest()


def write_prose(facts: dict, s: Settings) -> tuple[str, list[str]]:
    """Returns (summary, follow-ups) or raises ProseUnavailable."""
    user = user_prompt(facts)
    try:
        res = httpx.post(
            f"{s.llm_base_url.rstrip('/')}/api/chat",
            timeout=s.llm_timeout_s,
            json={
                "model": s.llm_model,
                "stream": False,
                "think": False,
                "keep_alive": "30m",
                "format": ANSWER_SCHEMA,
                "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
                "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 800},
            },
        )
        res.raise_for_status()
        answer = json.loads(res.json()["message"]["content"])
    except (httpx.HTTPError, httpx.InvalidURL, KeyError, TypeError, ValueError) as exc:
        raise ProseUnavailable(str(exc)) from exc
    return checked(answer, user)


def checked(answer: object, user: str) -> tuple[str, list[str]]:
    """Shape and length limits, then every code the model wrote must be one it was given.

    Whitespace is collapsed, so the prose cannot open a line that looks like a section heading.
    """
    if not isinstance(answer, dict):
        raise ProseUnavailable("answer is not an object")
    summary, items = answer.get("tom_tat"), answer.get("viec_qa_can_bo_sung")
    if not isinstance(summary, str) or not isinstance(items, list):
        raise ProseUnavailable("bad shape")
    items = items[:MAX_ITEMS]  # extra items are dropped before they are judged
    if not all(isinstance(x, str) for x in items):
        raise ProseUnavailable("bad follow-ups")
    summary, items = " ".join(summary.split()), [" ".join(x.split()) for x in items]
    if not summary or len(summary) > MAX_SUMMARY or not all(0 < len(x) <= MAX_ITEM for x in items):
        raise ProseUnavailable("empty or too long")
    unknown = {code for text in (summary, *items) for code in CODE.findall(text)} - set(CODE.findall(user))
    if unknown:
        raise ProseUnavailable(f"codes not in the facts: {sorted(unknown)}")
    return summary, items
