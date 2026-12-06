# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Message to one customer: facts from its own notice, model prose checked for codes, counts, length and
each meal (its own part, every dish with its portions, the right action), else the template. The basis
ties a text to the notice content it was written for; the name guard keeps other customers out."""

from types import SimpleNamespace

import pytest

from app.core.settings import get_settings
from app.services import customer_message as cm

FACTS = {
    "incident": "INC-001",
    "customer": "Trường DEMO A - nhà ăn bán trú",
    "kind": "school",
    "meals": [
        {"date": "05/12/2026", "meal": "bữa trưa", "action": "recall", "dishes": [("Canh rau cải", 30)]},
        {"date": "06/12/2026", "meal": "bữa trưa", "action": "hold", "dishes": [("Canh rau cải", 30), ("Cơm", 30)]},
    ],
}
GOOD = (
    "Kính gửi Trường DEMO A - nhà ăn bán trú,\n"
    "Bữa trưa ngày 05/12/2026, trường đã nhận 30 suất Canh rau cải nằm trong diện nghi ngờ; bếp thu hồi các suất này. "
    "Xin không dùng tiếp, để riêng phần còn lại và theo dõi các em học sinh đã ăn; em nào đau bụng, buồn nôn "
    "thì đưa đi khám và báo bếp qua cổng khách hàng, đồng thời báo cho ba mẹ các em.\n"
    "Bữa trưa ngày 06/12/2026: bếp giữ lại 30 suất Canh rau cải và 30 suất Cơm, chuyến xe này sẽ không được giao; "
    "xin trường sắp xếp bữa ăn khác cho học sinh."
)
RECALL_PART, HOLD_PART = GOOD.split("Bữa trưa ngày 06/12/2026")


def fake_model(monkeypatch, answer):
    monkeypatch.setattr(cm, "chat_json", lambda *_a, **_k: answer)


def test_facts_name_only_this_customer_its_meals_and_what_to_do():
    text = cm.statements(FACTS)
    assert "Trường DEMO A" in text and "người ăn là học sinh" in text
    assert "30 suất Canh rau cải" in text and "05/12/2026" in text and "06/12/2026" in text
    assert "thu hồi" in text and "sẽ không được giao" in text and "bữa ăn khác cho học sinh" in text
    assert "SHP" not in text and "DP-" not in text  # shipment codes carry point codes


def test_factory_workers_are_the_eaters():
    assert "người lao động" in cm.statements({**FACTS, "kind": "factory"})


def test_good_model_text_is_used(monkeypatch):
    fake_model(monkeypatch, {"loi_nhan": GOOD})
    text, model = cm.draft_message(FACTS, get_settings())
    assert text == GOOD and model == get_settings().llm_model


def test_model_off_gives_a_template_for_this_customer(monkeypatch):
    fake_model(monkeypatch, None)
    text, model = cm.draft_message(FACTS, get_settings())
    assert model == "template" and text.startswith("Kính gửi Trường DEMO A")
    assert "30 suất Canh rau cải" in text and "05/12/2026" in text and "06/12/2026" in text
    assert "triệu chứng" in text and "sẽ không được giao" in text


@pytest.mark.parametrize(
    "bad",
    [
        {"loi_nhan": GOOD + " Xem lô LOT-9."},  # code not in the facts
        {"loi_nhan": GOOD.replace("30 suất", "40 suất")},  # count not in the facts
        {"loi_nhan": GOOD + " Có 30 học sinh mệt."},  # 30 is a fact, but as portions, not pupils
        {"loi_nhan": GOOD.replace("Bữa trưa ngày 06/12/2026", "Bữa trưa hôm nay")},  # a meal left out
        {"loi_nhan": GOOD.replace(" và 30 suất Cơm", "")},  # a dish left out
        {"loi_nhan": GOOD.replace("bếp thu hồi các suất này", "bếp giữ lại, không được giao")},  # recall told as hold
        {"loi_nhan": GOOD.replace("sẽ không được giao", "bếp sẽ đến thu hồi")},  # hold told as recall
        {"loi_nhan": GOOD + " Hai mươi em đã khỏe."},  # numbers in words
        {"loi_nhan": " ".join(["từ"] * 300)},  # too many words
        {"loi_nhan": "x" * 1700},  # too many characters
        {"loi_nhan": "   "},
        {"loi_nhan": 5},
        {"other": GOOD},
        "not a dict",
    ],
)
def test_rejected_answers_fall_back_to_template(monkeypatch, bad):
    fake_model(monkeypatch, bad)
    assert cm.draft_message(FACTS, get_settings())[1] == "template"


def test_parents_are_not_the_number_three():
    assert cm.checked({"loi_nhan": GOOD}, FACTS) == GOOD  # "ba mẹ" in GOOD
    assert cm.checked({"loi_nhan": GOOD + " Ba em đã khỏe."}, FACTS) is None


def test_template_passes_its_own_checks():
    factory = {**FACTS, "kind": "factory", "customer": "Nhà máy DEMO X - nhà ăn ca"}
    for facts in (FACTS, factory, {**FACTS, "meals": FACTS["meals"][1:]}, {**FACTS, "meals": FACTS["meals"][:1]}):
        text = cm.template_message(facts)
        assert cm.checked({"loi_nhan": text}, facts) == text


def test_counts_swapped_between_dishes_are_refused():
    facts = {**FACTS, "meals": [{**FACTS["meals"][0], "dishes": [("Canh rau cải", 30), ("Cơm", 25)]}]}
    right = "Kính gửi trường. Bữa trưa ngày 05/12/2026: 30 suất Canh rau cải và 25 suất Cơm; bếp sẽ đến thu hồi."
    assert cm.checked({"loi_nhan": right}, facts) == right
    reworded = right.replace("30 suất Canh rau cải và 25 suất Cơm", "món Canh rau cải có 30 suất, Cơm có 25 suất")
    assert cm.checked({"loi_nhan": reworded}, facts) == reworded
    swapped = right.replace("30 suất Canh rau cải và 25 suất Cơm", "25 suất Canh rau cải và 30 suất Cơm")
    assert cm.checked({"loi_nhan": swapped}, facts) is None


def test_two_meals_on_one_date_both_need_their_own_part():
    dinner = {**FACTS["meals"][1], "date": "05/12/2026", "meal": "bữa tối"}
    facts = {**FACTS, "meals": [FACTS["meals"][0], dinner]}
    text = RECALL_PART + "Bữa tối ngày 05/12/2026" + HOLD_PART
    assert cm.checked({"loi_nhan": text}, facts) == text
    assert cm.checked({"loi_nhan": RECALL_PART + "Bữa tối" + HOLD_PART}, facts) is None


def test_number_words_inside_names_and_everyday_phrases_are_not_refused():
    facts = {
        **FACTS,
        "customer": "Trường Tiểu học Hai Bà Trưng",
        "meals": [{**FACTS["meals"][0], "dishes": [("Thịt ba chỉ kho", 30)]}],
    }
    text = (
        "Kính gửi Trường Tiểu học Hai Bà Trưng, bữa trưa ngày 05/12/2026 trường đã nhận 30 suất Thịt ba chỉ kho "
        "nấu chín; bếp sẽ đến thu hồi. Chúc năm học tốt."
    )
    assert cm.checked({"loi_nhan": text}, facts) == text
    assert cm.checked({"loi_nhan": text + " Có ba em mệt."}, facts) is None


def test_meals_are_in_day_and_meal_order():
    def shipment(day, slot):
        return {"service_date": day, "meal_slot": slot, "action": "hold", "items": [{"dish": "Cơm", "portions": 1}]}

    notice = SimpleNamespace(
        delivery_point_id=1,
        customer_org_id=2,
        content={
            "incident": "INC-001",
            "shipments": [shipment("2026-12-05", "dinner"), shipment("2026-12-05", "lunch")],
        },
    )
    session = SimpleNamespace(get=lambda model, _id: SimpleNamespace(name="Điểm A", kind="school"))
    meals = cm.build_facts(session, notice)["meals"]
    assert [m["meal"] for m in meals] == ["bữa trưa", "bữa tối"]


class _Names:
    """Just enough of a session for the name guard: this customer, plus every customer's names and codes."""

    def __init__(self, points: list[tuple[str, str]], orgs: list[str]):
        self.points, self.orgs = points, orgs

    def get(self, model, _id):
        return (
            SimpleNamespace(name=self.points[0][0], code=self.points[0][1])
            if _id == "p"
            else SimpleNamespace(name=self.orgs[0])
        )

    def scalars(self, stmt):
        column = stmt.column_descriptions[0]
        if column["entity"].__name__ == "CustomerOrg":
            return self.orgs
        return [p[0] if column["name"] == "name" else p[1] for p in self.points]


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Kính gửi Trường DEMO A, mã DP-1.", []),  # own names only
        ("Như DP-12 đã nhận.", ["DP-12"]),  # another code that starts with this one's
        ("Như Trường DEMO AB đã nhận.", ["Trường DEMO AB"]),  # another name that starts with this one's
        ("Như trường demo ab đã nhận.", ["Trường DEMO AB"]),  # case does not hide it
        ("Kính gửi Trường DEMO A.", []),  # "DP-1" is no part of the text
    ],
)
def test_name_guard_finds_other_customers_even_inside_longer_names(text, found):
    session = _Names([("Trường DEMO A", "DP-1"), ("Trường DEMO AB", "DP-12")], ["Công ty A"])
    notice = SimpleNamespace(delivery_point_id="p", customer_org_id="o")
    assert cm.other_customer_names(session, notice, text) == found


def test_no_meals_skips_the_model(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("model must not be called")

    monkeypatch.setattr(cm, "chat_json", boom)
    text, model = cm.draft_message({**FACTS, "meals": []}, get_settings())
    assert model == "template" and "chưa có suất ăn nào" in text


def test_template_says_only_what_applies():
    only_hold = cm.template_message({**FACTS, "meals": FACTS["meals"][1:]})
    assert "giữ lại" in only_hold and "thu hồi" not in only_hold


def test_basis_follows_the_content_not_key_order():
    content = {"incident": "INC-001", "shipments": [{"shipment": "S1", "action": "hold"}]}
    reordered = {"shipments": [{"action": "hold", "shipment": "S1"}], "incident": "INC-001"}
    assert cm.basis(content) == cm.basis(reordered)
    assert cm.basis(content) != cm.basis({**content, "shipments": [*content["shipments"], {"shipment": "S2"}]})
