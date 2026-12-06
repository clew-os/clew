# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""What one customer's recall notice says, as facts for its message: the customer's own meals (date, meal,
delivered and recalled or held at the kitchen), dishes and portions, and what the customer must do.

`statements` is what the model reads; `template_message` is the fixed text used without a model.
"""

import hashlib
import json
from collections import defaultdict

from sqlalchemy.orm import Session

from app.models.enums import CustomerKind
from app.models.incident import RecallNotice
from app.models.kitchen_and_customers import CustomerOrg, DeliveryPoint
from app.services.report_prose import MEAL_VI

SLOT_ORDER = {"breakfast": 0, "lunch": 1, "dinner": 2}
EATERS = {CustomerKind.SCHOOL: "học sinh", CustomerKind.FACTORY: "người lao động"}
KIND_VI = {CustomerKind.SCHOOL: "trường học", CustomerKind.FACTORY: "nhà máy"}
RECALL_TODO = (
    "không dùng tiếp các món trên; để riêng phần còn lại, không đổ bỏ, chờ bếp đến thu hồi; theo dõi {eaters} "
    "đã ăn bữa này, ai có triệu chứng như đau bụng, buồn nôn, tiêu chảy thì đưa đi khám và báo ngay cho bếp "
    "qua cổng khách hàng"
)
HOLD_TODO = "chuyến xe chở bữa này đang bị giữ tại bếp và sẽ không được giao; xin sắp xếp bữa ăn khác cho {eaters}"


def basis(content: dict) -> str:
    """sha256 of a notice's content: what a message was written for."""
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _meal_order(item: tuple) -> tuple:
    (day, slot, action), _ = item
    return day, SLOT_ORDER.get(slot, 9), action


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
            for (d, slot, action), dishes in sorted(meals.items(), key=_meal_order)
        ],
    }


def meal_phrase(meal: dict) -> str:
    """'bữa trưa ngày 05/12/2026': how the facts, the template and a checked answer name one meal."""
    return f"{meal['meal']} ngày {meal['date']}"


def portions_text(meal: dict) -> str:
    return ", ".join(f"{n} suất {dish}" for dish, n in meal["dishes"])


def statements(facts: dict) -> str:
    eaters = EATERS.get(facts["kind"], "người ăn")
    lines = [
        f"Mã sự cố: {facts['incident']}.",
        f"Khách hàng: {facts['customer']} ({KIND_VI.get(facts['kind'], 'khách hàng')}; người ăn là {eaters}).",
    ]
    for m in facts["meals"]:
        meal = meal_phrase(m)
        if m["action"] == "recall":
            what = portions_text(m)
            lines.append(f"{meal.capitalize()}: đã giao; món trong diện nghi ngờ: {what}. Bếp sẽ đến thu hồi.")
            lines.append(f"Việc khách cần làm với {meal}: {RECALL_TODO.format(eaters=eaters)}.")
        else:
            lines.append(f"{meal.capitalize()}: chưa giao; bếp giữ lại tại bếp: {portions_text(m)}.")
            lines.append(f"Việc khách cần làm với {meal}: {HOLD_TODO.format(eaters=eaters)}.")
    if facts["meals"]:  # the exact openers the answer check looks for, one per meal
        lines.append("Mở đầu các đoạn: " + "; ".join(f"'{meal_phrase(m).capitalize()}'" for m in facts["meals"]) + ".")
    return "\n".join(lines)


def template_message(facts: dict) -> str:
    eaters = EATERS.get(facts["kind"], "người ăn")
    lines = [f"Kính gửi {facts['customer']},", f"Bếp đang xử lý sự cố an toàn thực phẩm {facts['incident']}."]
    for m in facts["meals"]:
        meal = meal_phrase(m).capitalize()
        if m["action"] == "recall":
            lines.append(
                f"{meal}: quý khách đã nhận {portions_text(m)}; các món này nằm trong diện nghi ngờ "
                "và bếp sẽ đến thu hồi. "
                f"Đề nghị quý khách {RECALL_TODO.format(eaters=eaters)}."
            )
        else:
            lines.append(f"{meal}: bếp giữ lại {portions_text(m)}; {HOLD_TODO.format(eaters=eaters)}.")
    if not facts["meals"]:
        lines.append("Hiện chưa có suất ăn nào của quý khách cần giữ lại hay thu hồi.")
    lines.append("Chi tiết từng chuyến xe xem ngay trong thông báo này. Xin cảm ơn quý khách.")
    return "\n".join(lines)
