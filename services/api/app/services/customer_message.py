# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""The kitchen's message to ONE customer about its recalled or held meals: code gives the facts, the
model writes prose, QA edits and approves. Only the approved text is shown, under that customer's notice.

Each recall notice (one per incident and delivery point) gets its own message, built only from that
notice: the customer's own meals, dishes and portions, delivered or held, and what the customer must do
in each case. The notice lists the same data as a table; the message says what it means for this
customer, in words a school can pass on to parents (a factory to its workers). The model sees no other
customer, no supplier and no complaint text. Its answer is refused (fixed template instead) when it names
a code not in the facts, writes a count not in the facts with the same noun, leaves out a meal's date,
spells a number out, or is empty or too long.

Every text keeps the sha256 of the notice content it was written for (its basis). A further lock that
changes the notice changes the basis, so an older text stops showing without any extra step.
"""

import hashlib
import json
import logging
import re
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.models.enums import CustomerKind
from app.models.incident import RecallNotice
from app.models.kitchen_and_customers import CustomerOrg, DeliveryPoint
from app.services.llm_json import chat_json, number_words, unknown_codes, unknown_counts
from app.services.report_prose import CODE, MEAL_VI

log = logging.getLogger("clew.customer_message")
DATE = re.compile(r"\d{2}/\d{2}/\d{4}")
# "ba mẹ" is "parents", not the number three.
PARENTS = re.compile(r"\bba\s+(?:mẹ|má)\b", re.I)
MAX_WORDS, MAX_CHARS = 220, 1600  # the prompt asks for 160 words; this is the hard limit

EATERS = {CustomerKind.SCHOOL: "học sinh", CustomerKind.FACTORY: "người lao động"}
KIND_VI = {CustomerKind.SCHOOL: "trường học", CustomerKind.FACTORY: "nhà máy"}
RECALL_TODO = (
    "không dùng tiếp các món trên; để riêng phần còn lại, không đổ bỏ, chờ bếp đến thu hồi; theo dõi {eaters} "
    "đã ăn bữa này, ai có triệu chứng như đau bụng, buồn nôn, tiêu chảy thì đưa đi khám và báo ngay cho bếp "
    "qua cổng khách hàng"
)
HOLD_TODO = "chuyến xe chở bữa này đang bị giữ tại bếp và sẽ không được giao; xin sắp xếp bữa ăn khác cho {eaters}"

SYSTEM_PROMPT = (
    "Bạn viết lời nhắn của bếp ăn gửi MỘT khách hàng (trường học hoặc nhà máy) về các suất ăn bị thu hồi hoặc "
    "bị giữ lại, bằng tiếng Việt đơn giản, lịch sự, tối đa 160 từ, không dùng markdown. "
    "Mở đầu bằng 'Kính gửi' và tên khách hàng trong DỮ KIỆN. Nói riêng từng bữa: bữa đã giao thì bếp thu hồi, "
    "bữa chưa giao thì bếp giữ lại và không giao. Nêu đủ các việc khách cần làm trong DỮ KIỆN, "
    "nói theo người ăn (học sinh hoặc người lao động; với học sinh, gọi cha mẹ là phụ huynh). "
    "Chỉ dùng thông tin trong DỮ KIỆN: chép đúng từng con số bằng chữ số, liền với danh từ đi sau nó "
    "(ví dụ '30 suất'), chép ngày đúng dạng trong DỮ KIỆN; không cộng, không làm tròn, không viết số bằng chữ, "
    "không thêm món, ngày, mã hay sự việc nào khác. Không nêu nguyên nhân, không nêu nhà cung cấp hay khách "
    "hàng khác, không đưa lời khuyên y tế ngoài các việc trong DỮ KIỆN."
)
ANSWER_SCHEMA = {"type": "object", "properties": {"loi_nhan": {"type": "string"}}, "required": ["loi_nhan"]}


def basis(content: dict) -> str:
    """sha256 of a notice's content: what a message was written for."""
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def build_facts(session: Session, notice: RecallNotice) -> dict:
    """This customer's meals from its own notice, one entry per (date, meal, recall/hold) with portions per dish."""
    point = session.get(DeliveryPoint, notice.delivery_point_id)
    org = session.get(CustomerOrg, notice.customer_org_id)
    meals: dict = defaultdict(lambda: defaultdict(int))
    for s in notice.content.get("shipments", []):
        for item in s.get("items", []):
            meals[(s["service_date"], s["meal_slot"], s["action"])][item["dish"]] += item["portions"]
    return {
        "incident": notice.content.get("incident", ""),
        "customer": point.name,
        "kind": org.kind,
        "meals": [
            {
                "date": f"{d[8:10]}/{d[5:7]}/{d[:4]}",
                "meal": MEAL_VI.get(slot, slot),
                "action": "recall" if action == "recall" else "hold",
                "dishes": sorted(dishes.items()),
            }
            for (d, slot, action), dishes in sorted(meals.items())
        ],
    }


def _dishes(meal: dict) -> str:
    return ", ".join(f"{n} suất {dish}" for dish, n in meal["dishes"])


def statements(facts: dict) -> str:
    eaters = EATERS.get(facts["kind"], "người ăn")
    lines = [
        f"Mã sự cố: {facts['incident']}.",
        f"Khách hàng: {facts['customer']} ({KIND_VI.get(facts['kind'], 'khách hàng')}; người ăn là {eaters}).",
    ]
    for m in facts["meals"]:
        meal = f"{m['meal']} ngày {m['date']}"
        if m["action"] == "recall":
            lines.append(f"{meal.capitalize()}: đã giao; món trong diện nghi ngờ: {_dishes(m)}. Bếp thu hồi.")
            lines.append(f"Việc khách cần làm với {meal}: {RECALL_TODO.format(eaters=eaters)}.")
        else:
            lines.append(f"{meal.capitalize()}: chưa giao; bếp giữ lại tại bếp: {_dishes(m)}.")
            lines.append(f"Việc khách cần làm với {meal}: {HOLD_TODO.format(eaters=eaters)}.")
    return "\n".join(lines)


def template_message(facts: dict) -> str:
    eaters = EATERS.get(facts["kind"], "người ăn")
    lines = [f"Kính gửi {facts['customer']},", f"Bếp đang xử lý sự cố an toàn thực phẩm {facts['incident']}."]
    for m in facts["meals"]:
        meal = f"{m['meal'].capitalize()} ngày {m['date']}"
        if m["action"] == "recall":
            lines.append(
                f"{meal}: quý khách đã nhận {_dishes(m)}; các món này nằm trong diện nghi ngờ và bếp thu hồi. "
                f"Đề nghị quý khách {RECALL_TODO.format(eaters=eaters)}."
            )
        else:
            lines.append(f"{meal}: bếp giữ lại {_dishes(m)}; {HOLD_TODO.format(eaters=eaters)}.")
    if not facts["meals"]:
        lines.append("Hiện chưa có suất ăn nào của quý khách cần giữ lại hay thu hồi.")
    lines.append("Chi tiết từng chuyến xe xem ngay trong thông báo này. Xin cảm ơn quý khách.")
    return "\n".join(lines)


def _without_known(text: str, facts_text: str) -> str:
    """`text` minus the codes and dates that are facts, so only counts and stray numbers remain."""
    for known in sorted(set(CODE.findall(facts_text)) | set(DATE.findall(facts_text)), key=len, reverse=True):
        text = text.replace(known, " ")
    return text


def checked(answer: dict | None, facts: dict) -> str | None:
    """The model's text when it passes every check, else None."""
    text = answer.get("loi_nhan") if isinstance(answer, dict) else None
    if not isinstance(text, str):
        return None
    text = "\n".join(line.strip() for line in text.strip().splitlines() if line.strip())
    if not text or len(text) > MAX_CHARS or len(text.split()) > MAX_WORDS:
        return None
    facts_text = statements(facts)
    if unknown_codes(text, facts_text) or any(m["date"] not in text for m in facts["meals"]):
        return None  # a code from nowhere, or a meal left out
    rest = _without_known(text, facts_text)
    if unknown_counts(rest, _without_known(facts_text, facts_text)) or number_words(PARENTS.sub(" ", rest)):
        return None
    return text


def draft_message(facts: dict, s: Settings) -> tuple[str, str]:
    """(text, model): the model's checked prose, or the fixed template with model 'template'."""
    if not facts["meals"]:
        return template_message(facts), "template"
    answer = chat_json(SYSTEM_PROMPT, "DỮ KIỆN:\n" + statements(facts), ANSWER_SCHEMA, s, num_predict=700)
    text = checked(answer, facts)
    if text is None:
        log.warning("customer message: model unavailable or rejected; using the template")
        return template_message(facts), "template"
    return text, s.llm_model


def other_customer_names(session: Session, notice: RecallNotice, text: str) -> list[str]:
    """Names and point codes of OTHER customers written in `text`: a message goes to one customer only."""
    point = session.get(DeliveryPoint, notice.delivery_point_id)
    org = session.get(CustomerOrg, notice.customer_org_id)
    own = {point.name, point.code, org.name}
    lowered = text.casefold()
    for name in sorted(own, key=len, reverse=True):  # own names may contain another's (e.g. "A" in "A2")
        lowered = lowered.replace(name.casefold(), " ")
    names = [*session.scalars(select(CustomerOrg.name)), *session.scalars(select(DeliveryPoint.name))]
    names += list(session.scalars(select(DeliveryPoint.code)))
    return sorted({n for n in names if n and n not in own and n.casefold() in lowered})


def shown(notice: RecallNotice) -> dict | None:
    """The approved text the customer sees under this notice, only while it was written for the notice as it is."""
    if notice.message_final and notice.message_final_basis == basis(notice.content):
        return {"text": notice.message_final, "approved_at": notice.message_approved_at}
    return None
