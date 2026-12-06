# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Short message to customers on a hold/recall notice: code gives the facts, the model writes prose.

The text goes to every customer that has a notice for the incident, so the facts are generic on
purpose: incident code, meal and date, and whether trucks are held at the kitchen and/or recalled.
No shipment codes (they carry delivery point codes of other customers), no incident title, no
complaint text. The answer is rejected (fixed template instead) when it names a code that is not
in the facts, has any other digit or a number in words, is empty or too long. QA edits and
approves; only approved text is shown.
"""

import logging
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.models.incident import Incident, Lock
from app.models.kitchen_and_customers import CustomerOrg, DeliveryPoint
from app.services.incident_view import affected_shipments
from app.services.llm_json import chat_json, number_words, unknown_codes
from app.services.report_prose import CODE, MEAL_VI

log = logging.getLogger("clew.customer_message")
DATE = re.compile(r"\d{2}/\d{2}/\d{4}")

MAX_WORDS, MAX_CHARS = 150, 1200  # the prompt asks for 120 words; this is the hard limit
HELD, OUT = {"held", "disposed"}, {"dispatched", "delivered"}

SYSTEM_PROMPT = (
    "Bạn viết lời nhắn ngắn của bếp ăn gửi các trường học và nhà máy là khách hàng, bằng tiếng Việt đơn giản, lịch sự, "
    "tối đa 120 từ, không dùng định dạng markdown. "
    "Chỉ dùng thông tin trong DỮ KIỆN; không thêm số liệu, mã, ngày hay sự việc nào khác. "
    "Nói chung chung điều gì đã xảy ra (bếp đang xử lý một sự cố an toàn thực phẩm), không nêu nguyên nhân, "
    "không nêu tên nhà cung cấp hay khách hàng khác, không đưa lời khuyên y tế. "
    "Nêu rõ bữa ăn và ngày liên quan, bếp đang giữ lại hoặc thu hồi các suất ăn nói trong DỮ KIỆN, "
    "và dặn khách: không dùng suất ăn của bữa đó, để riêng phần còn lại không đổ bỏ, "
    "báo cho bếp qua cổng khách hàng nếu có người có triệu chứng."
)
ANSWER_SCHEMA = {"type": "object", "properties": {"loi_nhan": {"type": "string"}}, "required": ["loi_nhan"]}


def build_facts(session: Session, incident: Incident, locks: list[Lock]) -> dict:
    shipments = [s for s in affected_shipments(session, incident, locks) if s["status"] in HELD | OUT]
    meals = sorted({(s["service_date"], s["meal_slot"]) for s in shipments})
    return {
        "incident": incident.code,
        "meals": [f"{MEAL_VI.get(m, m)} ngày {d[8:10]}/{d[5:7]}/{d[:4]}" for d, m in meals],
        "held": any(s["status"] in HELD for s in shipments),
        "recalled": any(s["status"] in OUT for s in shipments),
    }


def statements(facts: dict) -> str:
    meals = "; ".join(facts["meals"]) or "các bữa gần đây"
    return "\n".join(
        [
            f"Mã sự cố: {facts['incident']}.",
            f"Bữa ăn liên quan: {meals}.",
            f"Bếp giữ lại tại bếp các suất chưa giao: {'có' if facts['held'] else 'không'}.",
            f"Bếp thu hồi các suất đã giao: {'có' if facts['recalled'] else 'không'}.",
        ]
    )


def template_message(facts: dict) -> str:
    meals = "; ".join(facts["meals"]) or "các bữa gần đây"
    actions = [
        *(["đã giữ lại tại bếp các suất chưa giao"] if facts["held"] else []),
        *(["đang thu hồi các suất đã giao"] if facts["recalled"] else []),
    ]
    done = f" Bếp {' và '.join(actions)}." if actions else ""
    return (
        f"Kính gửi quý khách hàng,\n"
        f"Bếp đang xử lý sự cố an toàn thực phẩm {facts['incident']}, liên quan đến {meals}.{done}\n"
        "Đề nghị quý khách: không dùng suất ăn của bữa này; để riêng phần còn lại, không đổ bỏ; "
        "báo ngay cho bếp qua cổng khách hàng nếu có người có triệu chứng như đau bụng, buồn nôn, tiêu chảy.\n"
        "Chi tiết từng chuyến xem trong thông báo thu hồi. Xin cảm ơn quý khách."
    )


def checked(answer: dict | None, facts_text: str) -> str | None:
    """The model's text when it passes every check, else None."""
    text = answer.get("loi_nhan") if answer else None
    if not isinstance(text, str):
        return None
    text = "\n".join(line.strip() for line in text.strip().splitlines() if line.strip())
    if not text or len(text) > MAX_CHARS or len(text.split()) > MAX_WORDS:
        return None
    if unknown_codes(text, facts_text):
        return None
    # The facts hold no counts, so the only digits allowed are the incident code and the meal dates.
    rest = text
    for known in set(CODE.findall(facts_text)) | set(DATE.findall(facts_text)):
        rest = rest.replace(known, "")
    if re.search(r"\d", rest) or number_words(rest):
        return None
    return text


def draft_message(facts: dict, s: Settings) -> tuple[str, str]:
    """(text, model): the model's checked prose, or the fixed template with model 'template'."""
    if not facts["held"] and not facts["recalled"]:
        return template_message(facts), "template"  # nothing to say yet: the model made up actions in this case
    facts_text = statements(facts)
    text = checked(chat_json(SYSTEM_PROMPT, "DỮ KIỆN:\n" + facts_text, ANSWER_SCHEMA, s, num_predict=500), facts_text)
    if text is None:
        log.warning("customer message: model unavailable or rejected; using the template")
        return template_message(facts), "template"
    return text, s.llm_model


def customer_names_in(session: Session, text: str) -> list[str]:
    """Customer, delivery point names and point codes written in `text`. The same message is shown to
    every customer with a notice for the incident, so naming one would tell the others."""
    names = [*session.scalars(select(CustomerOrg.name)), *session.scalars(select(DeliveryPoint.name))]
    names += list(session.scalars(select(DeliveryPoint.code)))
    lowered = text.casefold()
    return sorted({n for n in names if n and n.casefold() in lowered})


def approved_for(session: Session, incident_ids: list) -> dict:
    """incident id -> approved message ({text, approved_by, approved_at}) for the customer portal."""
    rows = session.execute(
        select(
            Incident.id,
            Incident.customer_message_final,
            Incident.customer_message_approved_by,
            Incident.customer_message_approved_at,
        ).where(Incident.id.in_(incident_ids), Incident.customer_message_final.is_not(None))
    ).all()
    return {i: {"text": text, "approved_by": by, "approved_at": at} for i, text, by, at in rows}
