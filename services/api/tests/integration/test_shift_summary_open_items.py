# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""'Tóm tắt ca' through the gateway: the day's facts and the 'Việc còn mở' lists, director/QA/approver only."""

import pytest

from tests.integration.recall_scene import call, ok

pytestmark = pytest.mark.integration
ALLOWED = ["director-nam", "qa-lan", "approver-ha"]
REFUSED = ["chef-hung", "cskh-thu", "driver-tuan", "procurement-mai", "truong-a"]
LISTS = ["incidents", "unacknowledged_notices", "held_trucks", "open_coldchain_alerts", "open_complaints"]


@pytest.mark.parametrize("user", ALLOWED)
def test_shift_summary_facts(user):
    facts = ok(call("GET", "/reports/shift-summary", user))
    counts = [v for k, v in facts.items() if k not in ("date", "blocks") and isinstance(v, int)]
    assert counts and all(v >= 0 for v in counts)
    assert facts["blocks_total"] == sum(b["count"] for b in facts["blocks"])
    assert all(b["label"] for b in facts["blocks"])


@pytest.mark.parametrize("user", REFUSED)
def test_shift_summary_and_open_items_are_only_for_director_qa_approver(user):
    assert call("GET", "/reports/shift-summary", user).status_code == 403
    assert call("GET", "/reports/open-items", user).status_code == 403


def test_the_ai_paragraph_endpoint_is_gone():
    assert call("POST", "/reports/shift-summary/draft", "director-nam").status_code in (404, 405)


def test_shift_summary_rejects_a_bad_date():
    assert call("GET", "/reports/shift-summary", "director-nam", params={"date": "not-a-date"}).status_code == 422
    for far in ("0001-01-01", "9999-12-31"):  # parsed fine, but outside any business day bounds
        assert call("GET", "/reports/shift-summary", "director-nam", params={"date": far}).status_code == 422


@pytest.mark.parametrize("user", ALLOWED)
def test_open_items_has_the_five_lists(user):
    items = ok(call("GET", "/reports/open-items", user))
    assert list(items) == LISTS
    for name in LISTS:
        page = items[name]
        assert len(page["items"]) <= 50 and page["total"] >= len(page["items"])
    for incident in items["incidents"]["items"]:
        assert incident["stage"] and incident["stage_label"]
    opened = [i["opened_at"] for i in items["incidents"]["items"]]
    assert opened == sorted(opened)  # oldest first
