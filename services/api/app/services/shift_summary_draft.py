# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Short narrative of a day for the director. Numbers come from code; the model only words them.

The model gets the facts as plain Vietnamese lines, each number followed by its noun ("3 phiếu
nhận"). Every number in its paragraph must appear in those lines with the same noun, and numbers
spelled out are refused; otherwise (or when the model is off or slow) the paragraph is the same
lines joined by code. This catches a wrong number, not a wrong meaning: the director reads the
table beside it. The result is never stored.
"""

import logging
from datetime import date

from app.core.settings import Settings
from app.services.llm_json import chat_json, number_words, unknown_codes, unknown_counts

log = logging.getLogger("clew.shift_summary")
MAX_CHARS, MAX_SENTENCES = 900, 8

SYSTEM_PROMPT = (
    "Bạn viết đoạn tóm tắt ca làm việc của bếp ăn công nghiệp cho giám đốc, bằng tiếng Việt, 3 đến 6 câu, "
    "văn xuôi, không dùng gạch đầu dòng hay markdown. "
    "Chỉ dùng số liệu trong DỮ KIỆN và chép đúng từng con số bằng chữ số, liền với đúng danh từ đi sau nó "
    "trong DỮ KIỆN (ví dụ '3 phiếu nhận', '2 mẻ', '1 sự cố'); không viết số bằng chữ, không tính thêm, không làm tròn, "
    "không nhắc lại ngày, không thêm sự việc, nguyên nhân hay đánh giá nào khác. "
    "Nêu trước những việc cần giám đốc chú ý (chặn của hệ thống, sự cố, cảnh báo lạnh) nếu có."
)
ANSWER_SCHEMA = {"type": "object", "properties": {"tom_tat": {"type": "string"}}, "required": ["tom_tat"]}


def date_vi(day: str) -> str:
    return date.fromisoformat(day).strftime("%d/%m/%Y")


def count_lines(f: dict) -> list[str]:
    """One Vietnamese sentence per area. Zeros are stated, so 'none' is also a fact."""
    blocks = "; ".join(f"{b['label']}: {b['count']} lần" for b in f["blocks"])
    return [
        f"Nhận hàng: {f['receipts']} phiếu nhận, {f['lots_received']} lô; {f['receipts_refused']} lần nhận bị từ chối.",
        f"Chế biến: {f['batches_started']} mẻ bắt đầu nấu, {f['batches_finished']} mẻ nấu xong.",
        f"Lưu mẫu: {f['samples_stored']} mẫu được lưu.",
        f"Xuất hàng: {f['trucks_dispatched']} chuyến xe đã xuất, {f['trucks_held']} chuyến đang bị giữ, "
        f"{f['trucks_disposed']} chuyến đã hủy.",
        f"Hệ thống chặn thao tác sai: {f['blocks_total']} lần" + (f" ({blocks})." if blocks else "."),
        f"Sự cố: {f['incidents_opened']} sự cố mở mới, {f['incidents_contained']} sự cố đã khoanh vùng, "
        f"{f['incidents_closed']} sự cố đã đóng.",
        f"Kho lạnh: {f['coldchain_alerts']} cảnh báo nhiệt độ.",
    ]


def template_paragraph(facts: dict) -> str:
    return " ".join(count_lines(facts))


def checked(answer: dict | None, facts: dict) -> str | None:
    """The model's paragraph when every number (with its noun) and code in it comes from the facts, else None."""
    text = answer.get("tom_tat") if answer else None
    if not isinstance(text, str):
        return None
    text = " ".join(text.split())
    facts_text = "\n".join(count_lines(facts))
    if not text or len(text) > MAX_CHARS or text.count(". ") + 1 > MAX_SENTENCES:
        return None
    rest = text.replace(date_vi(facts["date"]), "")
    if unknown_counts(rest, facts_text) or number_words(rest) or unknown_codes(text, facts_text):
        return None
    return text


def draft_summary(facts: dict, s: Settings) -> tuple[str, str]:
    """(paragraph, model): the checked model text, or the template with model 'template'."""
    user = "DỮ KIỆN:\n" + "\n".join(count_lines(facts))
    text = checked(chat_json(SYSTEM_PROMPT, user, ANSWER_SCHEMA, s, num_predict=500), facts)
    if text is None:
        log.warning("shift summary: model unavailable or rejected; using the template")
        return template_paragraph(facts), "template"
    return text, s.llm_model
