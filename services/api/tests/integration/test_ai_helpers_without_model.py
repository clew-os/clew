# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""The two in-request local-model helpers through the gateway. CI has no Ollama, so each must work without it:
parse-text answers AI_UNAVAILABLE, the customer message falls back to code.

If a developer's stack does answer from a model, the checks that only hold without one are skipped.
"""

import uuid

import pytest

from app.models.incident import RecallNotice
from app.models.kitchen_and_customers import DeliveryPoint
from app.routers.incident_customer_message import _notice
from tests.integration.conftest import owner_execute
from tests.integration.recall_scene import call, confirm_suspects, ok, open_incident, recall_scene, wait_for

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


def test_customer_message_roles():
    base, notice = f"/incidents/{uuid.uuid4()}/customer-messages", uuid.uuid4()
    for user in ("cskh-thu", "director-nam", "chef-hung", "truong-a"):  # approver-ha also holds qa
        assert call("GET", base, user).status_code == 403
        assert call("POST", f"{base}/{notice}/draft", user).status_code == 403
        assert call("POST", f"{base}/{notice}/approve", user, json={"text": "x"}).status_code == 403
    assert call("GET", base, "qa-lan").status_code == 404


def _point_notice(session_factory, incident: dict, point_id: str) -> uuid.UUID:
    """A notice for a demo customer's point (the scene's own points have no portal user)."""
    with session_factory() as session:
        point = session.get(DeliveryPoint, uuid.UUID(point_id))
        notice = RecallNotice(
            incident_id=uuid.UUID(incident["id"]),
            customer_org_id=point.customer_org_id,
            delivery_point_id=point.id,
            content={
                "incident": incident["code"],
                "title": "Thu hồi / tạm giữ suất ăn",
                "delivery_point": point.name,
                "shipments": [
                    {
                        "shipment": f"SHP-PROBE-{uuid.uuid4().hex[:6]}",
                        "service_date": "2026-12-05",
                        "meal_slot": "lunch",
                        "action": "recall",
                        "items": [{"batch": "B-PROBE", "dish": "Canh rau cải", "portions": 30}],
                    }
                ],
            },
            audit_seq=1,
            audit_hash="0" * 64,
        )
        session.add(notice)
        session.commit()
        return notice.id


def test_each_notified_customer_gets_its_own_message_and_sees_only_its_own(session_factory, owner_engine):
    points = {p["customer_alias"]: p for p in ok(call("GET", "/delivery-points", "qa-lan"))}
    with recall_scene(session_factory, owner_engine, points=1) as scene:
        incident = open_incident("AI message probe", scene)
        confirm_suspects(incident["id"], scene)
        base = f"/incidents/{incident['id']}/customer-messages"
        # The worker writes the scene point's notice: one block per notified point, with that point's meals.
        [scene_block] = wait_for(lambda: ok(call("GET", base, "qa-lan")), 30, "worker makes the notice")
        assert {m["action"] for m in scene_block["meals"]} == {"recall", "hold"}  # a dispatched and a planned truck
        assert scene_block["draft"] is None and scene_block["approved_shown"] is False

        notice_id = _point_notice(session_factory, incident, points["truong-a"]["id"])
        try:
            _locked_read_is_fresh(session_factory, uuid.UUID(incident["id"]), notice_id)
            path = f"{base}/{notice_id}"
            mine = [b for b in ok(call("GET", base, "qa-lan")) if b["notice_id"] == str(notice_id)]
            assert [b["delivery_point"] for b in mine] == [points["truong-a"]["name"]]
            assert call("POST", f"{path}/approve", "qa-lan", json={"text": "x"}).status_code == 422  # nothing drafted
            elsewhere = f"/incidents/{uuid.uuid4()}/customer-messages/{notice_id}/draft"
            assert call("POST", elsewhere, "qa-lan").status_code == 404  # the notice belongs to another incident

            drafted = ok(call("POST", f"{path}/draft", "qa-lan"))
            assert drafted["draft"] and drafted["draft_current"] and drafted["approved"] is None
            if drafted["draft_model"] == "template":  # fixed text built from this customer's own notice
                assert drafted["draft"].startswith(f"Kính gửi {points['truong-a']['name']}")
                assert "30 suất Canh rau cải" in drafted["draft"] and "05/12/2026" in drafted["draft"]

            def portal(user: str) -> list[dict]:
                return [n for n in ok(call("GET", "/portal/notices", user)) if n["incident_id"] == incident["id"]]

            assert [n["kitchen_message"] for n in portal("truong-a")] == [None]  # drafts are never shown

            # The message goes to this customer only: another customer's point code is refused, its own name is fine.
            seen = drafted["content_basis"]  # the notice as QA saw it when the edit started
            other_text = f"Như điểm {points['truong-b']['code']}, xin chờ."
            other = call("PUT", path, "qa-lan", json={"text": other_text, "content_basis": seen})
            assert other.status_code == 422 and points["truong-b"]["code"] in other.json()["error"]["details"]["names"]
            edited = f"Kính gửi {points['truong-a']['name']}, xin đừng dùng 30 suất Canh rau cải trưa 05/12/2026."
            saved = ok(call("PUT", path, "qa-lan", json={"text": edited, "content_basis": seen}))
            assert saved["draft"] == edited and saved["draft_model"] == "qa" and saved["draft_current"]

            stale = call("POST", f"{path}/approve", "qa-lan", json={"text": drafted["draft"]})
            assert stale.status_code == 409  # QA must approve the text on screen, not an older one
            approved = ok(call("POST", f"{path}/approve", "qa-lan", json={"text": edited}))
            assert approved["approved"] == edited and approved["approved_by"] == "qa-lan" and approved["approved_shown"]

            shown = portal("truong-a")[0]["kitchen_message"]
            assert shown["text"] == edited and shown["approved_at"] and "approved_by" not in shown
            assert portal("truong-b") == []
            scene_now = next(b for b in ok(call("GET", base, "qa-lan")) if b["notice_id"] == scene_block["notice_id"])
            assert scene_now["draft"] is None  # one customer's message leaves the others alone

            # The notice changes (as after a further lock): the old text leaves the portal and cannot be approved.
            with session_factory() as session:
                notice = session.get(RecallNotice, notice_id)
                notice.content = {**notice.content, "shipments": [*notice.content["shipments"], _held_today()]}
                session.commit()
            after = next(b for b in ok(call("GET", base, "qa-lan")) if b["notice_id"] == str(notice_id))
            assert after["approved"] == edited and not after["approved_shown"] and not after["draft_current"]
            assert [n["kitchen_message"] for n in portal("truong-a")] == [None]
            changed = call("POST", f"{path}/approve", "qa-lan", json={"text": edited})
            assert changed.status_code == 409
            # An edit begun on the old notice is refused; one begun on the new notice is current at once.
            fixed = edited + " Bữa trưa 06/12/2026 không được giao."
            late = call("PUT", path, "qa-lan", json={"text": fixed, "content_basis": seen})
            assert late.status_code == 409
            redone = ok(call("PUT", path, "qa-lan", json={"text": fixed, "content_basis": after["content_basis"]}))
            assert redone["draft_current"] and redone["draft_model"] == "qa"
            redrafted = ok(call("POST", f"{path}/draft", "qa-lan"))
            assert redrafted["draft_current"] and len(redrafted["meals"]) == 2
        finally:
            owner_execute(owner_engine, "DELETE FROM recall_notice WHERE id = :i", i=str(notice_id))


def _locked_read_is_fresh(session_factory, incident_id: uuid.UUID, notice_id: uuid.UUID) -> None:
    """Sessions keep loaded rows after a commit; the locked read must still see another writer's change,
    or a draft written for an older notice could keep that writer's newer basis."""
    with session_factory() as mine:
        assert _notice(mine, incident_id, notice_id).message_draft_basis is None
        mine.commit()
        with session_factory() as theirs:
            theirs.get(RecallNotice, notice_id).message_draft_basis = "f" * 64
            theirs.commit()
        assert _notice(mine, incident_id, notice_id, for_update=True).message_draft_basis == "f" * 64
        mine.rollback()
    with session_factory() as session:
        session.get(RecallNotice, notice_id).message_draft_basis = None
        session.commit()


def _held_today() -> dict:
    return {
        "shipment": f"SHP-PROBE-{uuid.uuid4().hex[:6]}",
        "service_date": "2026-12-06",
        "meal_slot": "lunch",
        "action": "hold",
        "items": [{"batch": "B-PROBE", "dish": "Canh rau cải", "portions": 30}],
    }
