# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Message to customers: facts from code, model prose checked for codes, numbers and length, else the template."""

import pytest

from app.core.settings import get_settings
from app.services import customer_message as cm

FACTS = {"incident": "INC-001", "meals": ["bữa trưa ngày 05/12/2026"], "held": True, "recalled": True}
GOOD = (
    "Bếp đang xử lý một sự cố an toàn thực phẩm liên quan đến bữa trưa ngày 05/12/2026. "
    "Bếp giữ lại và thu hồi các suất ăn. Xin đừng dùng suất ăn của bữa đó, hãy để riêng phần còn lại "
    "và báo cho bếp qua cổng khách hàng nếu có người có triệu chứng."
)


def fake_model(monkeypatch, answer):
    monkeypatch.setattr(cm, "chat_json", lambda *_a, **_k: answer)


def test_facts_are_generic_no_shipment_codes_or_title():
    text = cm.statements(FACTS)
    assert "INC-001" in text and "bữa trưa ngày 05/12/2026" in text
    assert "SHP" not in text


def test_good_model_text_is_used(monkeypatch):
    fake_model(monkeypatch, {"loi_nhan": GOOD})
    text, model = cm.draft_message(FACTS, get_settings())
    assert text == GOOD and model == get_settings().llm_model


def test_model_off_gives_template_with_the_facts(monkeypatch):
    fake_model(monkeypatch, None)
    text, model = cm.draft_message(FACTS, get_settings())
    assert model == "template" and "INC-001" in text and "05/12/2026" in text
    assert "không dùng suất ăn" in text and "triệu chứng" in text


@pytest.mark.parametrize(
    "bad",
    [
        {"loi_nhan": GOOD + " Xem lô LOT-9."},  # code not in the facts
        {"loi_nhan": GOOD + " Có 40 người bị ảnh hưởng."},  # number not in the facts
        {"loi_nhan": GOOD + " Có 1 học sinh nhập viện."},  # 1 is in "INC-001", but no count is a fact
        {"loi_nhan": GOOD + " Hai mươi học sinh đã khỏe."},  # numbers in words
        {"loi_nhan": " ".join(["từ"] * 200)},  # too many words
        {"loi_nhan": "x" * 1300},  # too many characters
        {"loi_nhan": "   "},
        {"loi_nhan": 5},
        {"other": GOOD},
    ],
)
def test_rejected_answers_fall_back_to_template(monkeypatch, bad):
    fake_model(monkeypatch, bad)
    assert cm.draft_message(FACTS, get_settings())[1] == "template"


def test_the_incident_code_and_date_in_the_text_are_allowed():
    assert cm.checked({"loi_nhan": "Sự cố INC-001 ngày 05/12/2026."}, cm.statements(FACTS))


def test_nothing_held_or_recalled_skips_the_model(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("model must not be called")

    monkeypatch.setattr(cm, "chat_json", boom)
    quiet = {**FACTS, "meals": [], "held": False, "recalled": False}
    text, model = cm.draft_message(quiet, get_settings())
    assert model == "template" and "các bữa gần đây" in text and "Bếp đã giữ lại" not in text


def test_template_names_only_the_actions_that_apply():
    only_hold = cm.template_message({**FACTS, "recalled": False})
    assert "giữ lại tại bếp" in only_hold and "thu hồi các suất đã giao" not in only_hold
