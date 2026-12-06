# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Incident intake and close order through the gateway, on a private recall scene:
report before close (P5), reject, report reopened by a later lock, one-complaint incidents,
duplicate refusal and attach, the incident's own suspect list, complaint photos (own org only)
and the trace portion count."""

import uuid
from datetime import timedelta

import httpx
import pytest

from app.core.business_time import service_date
from tests.integration.gateway_tokens import GATEWAY, auth, user_token
from tests.integration.recall_scene import (
    approve_report,
    call,
    close_incident,
    confirm_suspects,
    incident_detail,
    ok,
    open_incident,
    recall_scene,
    wait_for,
)

pytestmark = pytest.mark.integration
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\rIHDR" + b"\x00" * 24


@pytest.fixture
def scene(session_factory, owner_engine):
    with recall_scene(session_factory, owner_engine, points=3) as s:
        yield s


def complain(point_id, **extra) -> dict:
    body = {
        "delivery_point_id": str(point_id),
        "channel": "phone",
        "service_date": str(service_date()),
        "meal_slot": "lunch",
        "affected_count": 2,
        "description": "đau bụng",
        **extra,
    }
    return ok(call("POST", "/complaints", "cskh-thu", json=body), 201)


def open_with(scene, title: str, complaint_ids: list[str]) -> httpx.Response:
    res = call("POST", "/incidents", "qa-lan", json={"title": title, "complaint_ids": complaint_ids})
    if res.status_code == 201:
        scene.incident_ids.append(res.json()["id"])
    return res


def complaint_status(complaint_id: str) -> str:
    return next(c["status"] for c in ok(call("GET", "/complaints", "qa-lan")) if c["id"] == complaint_id)


def test_close_needs_an_approved_report_and_reject_lets_qa_ask_again(scene):
    incident = open_incident("Report first", scene)
    request_path = f"/incidents/{incident['id']}/close-requests"
    refused = call("POST", request_path, "qa-lan", json={"note": "xong"})
    assert refused.status_code == 422
    error = refused.json()["error"]
    assert error["code"] == "P5_REPORT_NOT_APPROVED" and error["rule"] == "P5"

    approve_report(incident["id"])
    first = ok(call("POST", request_path, "qa-lan", json={"note": "xong"}), 201)
    assert call("POST", f"/close-requests/{first['id']}/reject", "approver-ha", json={"note": " "}).status_code == 422
    rejected = ok(call("POST", f"/close-requests/{first['id']}/reject", "approver-ha", json={"note": "Chưa hủy xe"}))
    assert rejected["status"] == "rejected" and rejected["decision_note"] == "Chưa hủy xe"
    detail = incident_detail(incident["id"])
    assert detail["status"] != "closed"
    # The rejection reopens the report so QA can act on the note; a new request needs it approved again.
    assert detail["report_final"] is None and detail["report_draft"] == "Báo cáo kiểm thử"
    again = call("POST", request_path, "qa-lan", json={"note": "đã hủy xe"})
    assert again.json()["error"]["code"] == "P5_REPORT_NOT_APPROVED"
    approve_report(incident["id"])

    second = ok(call("POST", request_path, "qa-lan", json={"note": "đã hủy xe"}), 201)
    assert ok(call("POST", f"/close-requests/{second['id']}/approve", "approver-ha"))["status"] == "closed"


def test_incident_from_one_complaint_then_duplicates_are_refused_and_new_ones_attach(scene):
    points = list(scene.codes_by_point)
    first, second, third = (complain(p) for p in points)

    opened = open_with(scene, f"Phản ánh {first['code']} - điểm 0", [first["id"]])
    assert opened.status_code == 201
    incident_id = opened.json()["id"]
    assert complaint_status(first["id"]) == "linked"

    again = open_with(scene, "Trùng", [first["id"], second["id"]])  # one taken complaint refuses them all
    assert again.status_code == 409 and again.json()["error"]["code"] == "COMPLAINT_NOT_OPEN"
    assert complaint_status(second["id"]) == "open"

    attach_path = f"/incidents/{incident_id}/complaints"
    assert call("POST", attach_path, "cskh-thu", json={"complaint_ids": [second["id"]]}).status_code == 403
    attached = ok(call("POST", attach_path, "qa-lan", json={"complaint_ids": [second["id"]]}))
    assert attached["id"] == incident_id
    assert {c["id"] for c in incident_detail(incident_id)["complaints"]} == {first["id"], second["id"]}
    assert complaint_status(second["id"]) == "linked"

    # The cluster card of this batch now points at the open incident, so the UI offers "attach", not "open".
    cluster = next(
        s for s in ok(call("GET", "/complaints/cluster-suggestions", "qa-lan")) if s["batch_id"] == str(scene.batch_id)
    )
    assert cluster["open_incident_id"] == incident_id and cluster["open_incident_code"].startswith("INC-")
    assert complaint_status(third["id"]) == "open" and third["id"] in cluster["complaint_ids"]

    repeat = call("POST", attach_path, "qa-lan", json={"complaint_ids": [second["id"]]})
    assert repeat.status_code == 409 and repeat.json()["error"]["code"] == "COMPLAINT_NOT_OPEN"
    unknown = call("POST", attach_path, "qa-lan", json={"complaint_ids": [str(uuid.uuid4())]})
    assert unknown.status_code == 404

    close_incident(incident_id)
    late = call("POST", attach_path, "qa-lan", json={"complaint_ids": [third["id"]]})
    assert late.status_code == 409 and late.json()["error"]["code"] == "INCIDENT_CLOSED"
    assert complaint_status(third["id"]) == "open"


def test_a_complaint_attached_after_approval_reopens_the_report_and_blocks_the_pending_close(scene):
    points = list(scene.codes_by_point)
    first, second = (complain(p) for p in points[:2])
    incident_id = open_with(scene, "Reopen", [first["id"]]).json()["id"]
    approve_report(incident_id)
    pending = ok(call("POST", f"/incidents/{incident_id}/close-requests", "qa-lan", json={"note": "xong"}), 201)

    ok(call("POST", f"/incidents/{incident_id}/complaints", "qa-lan", json={"complaint_ids": [second["id"]]}))
    assert incident_detail(incident_id)["report_final"] is None  # the approved text no longer covers the incident
    blocked = call("POST", f"/close-requests/{pending['id']}/approve", "approver-ha")
    assert blocked.status_code == 422 and blocked.json()["error"]["code"] == "P5_REPORT_NOT_APPROVED"
    assert incident_detail(incident_id)["status"] != "closed"

    ok(call("POST", f"/close-requests/{pending['id']}/reject", "approver-ha", json={"note": "Thiếu phản ánh mới"}))
    close_incident(incident_id)


def test_more_suspects_locked_after_approval_reopen_the_report(scene):
    incident = open_incident("Reopen on lock", scene)
    approve_report(incident["id"])
    assert incident_detail(incident["id"])["report_final"] == "Báo cáo kiểm thử"

    confirm_suspects(incident["id"], scene)  # the approved text described the incident before this lock
    detail = incident_detail(incident["id"])
    assert detail["report_final"] is None and detail["report_draft"] == "Báo cáo kiểm thử"
    refused = call("POST", f"/incidents/{incident['id']}/close-requests", "qa-lan", json={"note": "xong"})
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "P5_REPORT_NOT_APPROVED"

    # Let the worker finish the notices for this lock before the scene's points are dropped.
    wait_for(lambda: len(incident_detail(incident["id"])["notices"]) == scene.points, 30, "worker makes notices")
    close_incident(incident["id"])  # approves the reopened report again, then the four-eyes close


def test_incident_suspects_come_from_its_own_complaints_even_after_close(scene):
    points = list(scene.codes_by_point)
    complaints = [complain(p) for p in points[:2]]
    incident = open_with(scene, "Suspects", [c["id"] for c in complaints]).json()
    path = f"/incidents/{incident['id']}/suspects"

    suspects = ok(call("GET", path, "qa-lan"))
    assert [s["batch_id"] for s in suspects] == [str(scene.batch_id)]
    assert suspects[0]["n_points"] == 2 and suspects[0]["n_complaints"] == 2
    assert set(suspects[0]["complaint_ids"]) == {c["id"] for c in complaints}
    assert ok(call("GET", path, "approver-ha"))
    assert call("GET", path, "chef-hung").status_code == 403
    assert call("GET", f"/incidents/{uuid.uuid4()}/suspects", "qa-lan").status_code == 404

    close_incident(incident["id"])  # complaints are resolved now: the 48 h cluster query no longer sees them
    assert [s["batch_id"] for s in ok(call("GET", path, "qa-lan"))] == [str(scene.batch_id)]


def test_trace_counts_only_portions_that_left_the_kitchen(scene):
    result = ok(call("GET", f"/lineage/batch/{scene.batch_id}?direction=forward", "qa-lan"))
    points = [n for n in result["nodes"] if n["type"] == "delivery_point"]
    assert len(points) == scene.points
    # Each point has a planned truck and a dispatched truck of 10 portions: only the dispatched one counts.
    assert {n["portions"] for n in points} == {10}


def test_complaint_photos_are_listed_and_only_the_own_org_can_open_them():
    portal_points = ok(call("GET", "/portal/delivery-points", "truong-a"))
    upload = {"file": ("a.png", PNG + uuid.uuid4().bytes, "image/png")}
    photo = ok(call("POST", "/portal/files", "truong-a", files=upload), 201)
    body = {
        "delivery_point_id": portal_points[0]["id"],
        "service_date": str(service_date() - timedelta(days=2)),  # no truck that day: leaves clusters alone
        "meal_slot": "breakfast",
        "affected_count": 1,
        "description": "ảnh minh chứng",
        "file_ids": [photo["id"]],
    }
    created = ok(call("POST", "/portal/complaints", "truong-a", json=body), 201)
    assert created["file_ids"] == [photo["id"]]

    mine = next(c for c in ok(call("GET", "/portal/complaints", "truong-a"))["complaints"] if c["id"] == created["id"])
    assert mine["file_ids"] == [photo["id"]]
    assert created["id"] not in {c["id"] for c in ok(call("GET", "/portal/complaints", "truong-b"))["complaints"]}
    ops = next(c for c in ok(call("GET", "/complaints", "qa-lan")) if c["id"] == created["id"])
    assert ops["file_ids"] == [photo["id"]]

    for user, status in {"truong-a": 200, "truong-b": 404}.items():
        res = httpx.get(f"{GATEWAY}/api/v1/portal/files/{photo['id']}", headers=auth(user_token(user)))
        assert res.status_code == status
    # Children may be in the photos: inside the company only cskh, qa and the approver see them.
    for user, sees in {"cskh-thu": True, "qa-lan": True, "chef-hung": False, "director-nam": False}.items():
        listed = next(c for c in ok(call("GET", "/complaints", user)) if c["id"] == created["id"])
        assert listed["file_ids"] == ([photo["id"]] if sees else []), user
        res = httpx.get(f"{GATEWAY}/api/v1/files/{photo['id']}", headers=auth(user_token(user)))
        assert res.status_code == (200 if sees else 404), user
