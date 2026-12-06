# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""The three local-model helpers through the gateway. CI has no Ollama, so each must work without it:
parse-text answers AI_UNAVAILABLE, the customer message and the shift summary fall back to code.

If a developer's stack does answer from a model, the checks that only hold without one are skipped.
"""

import uuid

import pytest

from app.models.incident import RecallNotice
from app.models.kitchen_and_customers import DeliveryPoint
from tests.integration.conftest import owner_execute
from tests.integration.recall_scene import call, confirm_suspects, ok, open_incident, recall_scene

pytestmark = pytest.mark.integration
PASTE = {"text": "Trưa nay trường A có 12 cháu đau bụng sau bữa ăn"}


@pytest.mark.parametrize("user", ["cskh-thu", "qa-lan"])
def test_parse_text_without_model_says_ai_unavailable(user):
    res = call("POST", "/complaints/parse-text", user, json=PASTE)
    if res.status_code == 200:
        pytest.skip("a local model answered; the no-model path cannot be checked here")
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "AI_UNAVAILABLE"


# approver-ha also holds qa in the demo realm, so it is not in the refused list.
@pytest.mark.parametrize("user", ["chef-hung", "driver-tuan", "procurement-mai", "director-nam", "truong-a"])
def test_parse_text_is_only_for_cskh_and_qa(user):
    assert call("POST", "/complaints/parse-text", user, json=PASTE).status_code == 403


def test_parse_text_rejects_empty_text():
    assert call("POST", "/complaints/parse-text", "cskh-thu", json={"text": ""}).status_code == 422


@pytest.mark.parametrize("user", ["director-nam", "qa-lan", "approver-ha"])
def test_shift_summary_facts_and_template_draft(user):
    facts = ok(call("GET", "/reports/shift-summary", user))
    counts = [v for k, v in facts.items() if k not in ("date", "blocks") and isinstance(v, int)]
    assert counts and all(v >= 0 for v in counts)
    assert facts["blocks_total"] == sum(b["count"] for b in facts["blocks"])
    assert all(b["label"] for b in facts["blocks"])
    draft = ok(call("POST", "/reports/shift-summary/draft", user, params={"date": facts["date"]}))
    assert draft["text"] and draft["ai_used"] == (draft["model"] != "template")
    if draft["model"] == "template":  # the template states the numbers code computed
        assert f"{facts['receipts']} phiếu nhận" in draft["text"]


@pytest.mark.parametrize("user", ["chef-hung", "cskh-thu", "driver-tuan", "procurement-mai", "truong-a"])
def test_shift_summary_is_only_for_director_qa_approver(user):
    assert call("GET", "/reports/shift-summary", user).status_code == 403
    assert call("POST", "/reports/shift-summary/draft", user).status_code == 403


def test_shift_summary_rejects_a_bad_date():
    assert call("GET", "/reports/shift-summary", "director-nam", params={"date": "not-a-date"}).status_code == 422
    for far in ("0001-01-01", "9999-12-31"):  # parsed fine, but outside any business day bounds
        assert call("GET", "/reports/shift-summary", "director-nam", params={"date": far}).status_code == 422


def test_customer_message_roles():
    missing = str(uuid.uuid4())
    for user in ("cskh-thu", "director-nam", "chef-hung", "truong-a"):  # approver-ha also holds qa
        assert call("GET", f"/incidents/{missing}/customer-message", user).status_code == 403
        assert call("POST", f"/incidents/{missing}/customer-message/draft", user).status_code == 403
        approve = call("POST", f"/incidents/{missing}/customer-message/approve", user, json={"text": "x"})
        assert approve.status_code == 403
    assert call("GET", f"/incidents/{missing}/customer-message", "qa-lan").status_code == 404


def test_customer_message_draft_edit_approve_and_only_the_notified_org_sees_it(session_factory, owner_engine):
    points = {p["customer_alias"]: p for p in ok(call("GET", "/delivery-points", "qa-lan"))}
    with recall_scene(session_factory, owner_engine, points=1) as scene:
        incident = open_incident("AI message probe", scene)
        confirm_suspects(incident["id"], scene)
        base = f"/incidents/{incident['id']}/customer-message"
        assert ok(call("GET", base, "qa-lan"))["approved"] is None
        assert call("POST", f"{base}/approve", "qa-lan", json={"text": "x"}).status_code == 422  # nothing drafted

        drafted = ok(call("POST", f"{base}/draft", "qa-lan"))
        assert drafted["draft"] and drafted["approved"] is None
        if drafted["draft_model"] == "template":  # fixed text built from the facts
            assert incident["code"] in drafted["draft"] and "triệu chứng" in drafted["draft"]

        # A notice for truong-a's point only; truong-b gets none for this incident.
        with session_factory() as session:
            point = session.get(DeliveryPoint, uuid.UUID(points["truong-a"]["id"]))
            session.add(
                RecallNotice(
                    incident_id=uuid.UUID(incident["id"]),
                    customer_org_id=point.customer_org_id,
                    delivery_point_id=point.id,
                    content={"incident": incident["code"], "title": "t", "delivery_point": point.name, "shipments": []},
                    audit_seq=1,
                    audit_hash="0" * 64,
                )
            )
            session.commit()
        try:

            def mine(user: str) -> list[dict]:
                return [n for n in ok(call("GET", "/portal/notices", user)) if n["incident_id"] == incident["id"]]

            assert [n["kitchen_message"] for n in mine("truong-a")] == [None]  # drafts are never shown

            # Every notified customer sees the same text, so naming one of them is refused.
            named = call("PUT", base, "qa-lan", json={"text": f"Điểm {points['truong-a']['code']} đừng dùng suất ăn."})
            assert named.status_code == 422 and points["truong-a"]["code"] in named.json()["error"]["details"]["names"]

            edited = "Bếp đang giữ lại suất ăn; xin đừng dùng và báo cho bếp nếu có người mệt."
            saved = ok(call("PUT", base, "qa-lan", json={"text": edited}))
            assert saved["draft"] == edited and saved["draft_model"] == "qa"  # QA's words now, not the model's
            assert [n["kitchen_message"] for n in mine("truong-a")] == [None]  # still only a draft

            stale = call("POST", f"{base}/approve", "qa-lan", json={"text": drafted["draft"]})
            assert stale.status_code == 409  # QA must approve the text on screen, not an older one
            approved = ok(call("POST", f"{base}/approve", "qa-lan", json={"text": edited}))
            assert approved["approved"] == edited and approved["approved_by"] == "qa-lan" and approved["approved_at"]

            shown = mine("truong-a")[0]["kitchen_message"]
            assert shown["text"] == edited and shown["approved_at"] and "approved_by" not in shown
            assert mine("truong-b") == []

            # A further lock changes what the message would say: it leaves the portal until approved again.
            confirm_suspects(incident["id"], scene)
            assert ok(call("GET", base, "qa-lan"))["approved"] is None
            assert [n["kitchen_message"] for n in mine("truong-a")] == [None]
        finally:
            owner_execute(owner_engine, "DELETE FROM recall_notice WHERE incident_id = :i", i=incident["id"])
