# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Message to one customer: facts from its own notice, model prose checked for codes, counts, dates and
length, else the template. The basis ties a text to the notice content it was written for."""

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
    "Bữa trưa ngày 06/12/2026 đang bị giữ tại bếp và sẽ không được giao; xin trường sắp xếp bữa ăn khác cho học sinh."
)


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
