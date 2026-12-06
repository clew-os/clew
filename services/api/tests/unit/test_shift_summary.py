# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Shift summary: every number the model writes must be in the facts; labels cover every blocking code."""

import pytest

from app.core.reason_codes import ReasonCode
from app.core.settings import get_settings
from app.services import shift_summary_draft as ss
from app.services.shift_summary_facts import REASON_LABEL_VI

FACTS = {
    "date": "2026-12-06",
    "receipts": 3,
    "lots_received": 9,
    "receipts_refused": 1,
    "batches_started": 6,
    "batches_finished": 5,
    "samples_stored": 5,
    "trucks_dispatched": 4,
    "trucks_held": 1,
    "trucks_disposed": 0,
    "blocks_total": 4,
    "blocks": [
        {"reason_code": "P1_TEMP_OUT_OF_RANGE", "label": "Nhiệt độ hàng nhận vượt ngưỡng", "count": 3},
        {"reason_code": "P3_SAMPLE_MISSING", "label": "Chưa lưu mẫu", "count": 1},
    ],
    "incidents_opened": 1,
    "incidents_contained": 1,
    "incidents_closed": 0,
    "coldchain_alerts": 2,
}
GOOD = "Nhận 3 phiếu, 9 lô, 1 lần bị từ chối. Hệ thống chặn 4 lần. Có 1 sự cố mới và 2 cảnh báo lạnh."


def fake_model(monkeypatch, answer):
    monkeypatch.setattr(ss, "chat_json", lambda *_a, **_k: answer)


def test_every_blocking_reason_code_has_a_vietnamese_label():
    blocking = {c.value for c in ReasonCode if c.value[:2] in ("P1", "P2", "P3", "P4")}
    blocking -= {ReasonCode.P1_SUPPLIER_CERT_EXPIRING.value}  # a warning: never logged as a block
    assert blocking == set(REASON_LABEL_VI)


def test_template_states_every_count_including_zero():
    text = ss.template_paragraph(FACTS)
    for fragment in (
        "3 phiếu nhận",
        "9 lô",
        "1 lần nhận bị từ chối",
        "0 chuyến đã hủy",
        "Chưa lưu mẫu: 1 lần",
        "2 cảnh báo",
    ):
        assert fragment in text
    assert "chặn thao tác sai: 0 lần." in ss.template_paragraph({**FACTS, "blocks": [], "blocks_total": 0})


def test_checked_model_text_is_used(monkeypatch):
    fake_model(monkeypatch, {"tom_tat": GOOD})
    assert ss.draft_summary(FACTS, get_settings()) == (GOOD, get_settings().llm_model)


@pytest.mark.parametrize(
    "bad",
    [
        {"tom_tat": GOOD + " Có thêm 7 lô bị trả lại."},  # a number that is not a fact
        {"tom_tat": "Nhận 30 phiếu."},
        {"tom_tat": "Có 3 sự cố mới."},  # 3 is a fact (3 phiếu nhận), but not of incidents
        {"tom_tat": "Có 4 cảnh báo nhiệt độ."},  # 4 is the blocks total, not the alerts
        {"tom_tat": "Có hai sự cố mới."},  # a number in words cannot be checked
        {"tom_tat": "Chặn tăng 5% so với hôm qua."},
        {"tom_tat": "Ngày 6 tháng 12 có 3 phiếu."},  # the date digits are not free numbers
        {"tom_tat": "Xem lô LOT-9."},
        {"tom_tat": "x " * 600},
        {"tom_tat": ""},
        {"tom_tat": ["list"]},
        {},
    ],
)
def test_untrusted_numbers_fall_back_to_template(monkeypatch, bad):
    fake_model(monkeypatch, bad)
    text, model = ss.draft_summary(FACTS, get_settings())
    assert model == "template" and text == ss.template_paragraph(FACTS)


def test_model_off_gives_template(monkeypatch):
    fake_model(monkeypatch, None)
    assert ss.draft_summary(FACTS, get_settings())[1] == "template"


def test_the_exact_date_may_appear():
    assert ss.checked({"tom_tat": "Ngày 06/12/2026 nhận 3 phiếu."}, FACTS)


def test_number_formatting_variants_of_a_fact_pass():
    facts = {**FACTS, "lots_received": 1200}
    assert ss.checked({"tom_tat": "Nhận 1.200 lô."}, facts)
