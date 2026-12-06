# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
# ruff: noqa: F811  (the module-scoped fixtures are imported from the vertical-slice test, as pytest names them)
"""Kitchen limits and corrections through the gateway: sensory refusal, portions on trucks,
only intermediates as input batches, Mẫu 3 pass/fail, removing an input, cancelling a batch."""

import pytest

from app.core.business_time import service_date
from tests.integration.test_vertical_slice_kitchen import (  # noqa: F401  (fixtures are shared)
    blocked,
    call,
    document_id,
    master,
    ok,
    receiving,
)

pytestmark = pytest.mark.integration
TODAY = str(service_date())


def fresh_lot(master, document_id, qty: str = "20") -> dict:
    body = receiving(master, "NCC-03", "GA", "2.5", [document_id])
    body["lines"][0]["qty_kg"] = qty
    return ok(call("POST", "/receivings", "procurement-mai", json=body), 201)["lots"][0]


def start_batch(master, dish: str = "GA-RANG", planned: int = 10) -> dict:
    body = {
        "dish_id": master["d"][dish]["id"],
        "service_date": TODAY,
        "meal_slot": "dinner",
        "portions_planned": planned,
    }
    return ok(call("POST", "/batches", "chef-hung", json=body), 201)


def finished_batch(master, document_id, dish: str = "GA-RANG", portions: int = 10) -> dict:
    batch = start_batch(master, dish, portions)
    lot = fresh_lot(master, document_id)
    ok(call("POST", f"/batches/{batch['id']}/inputs", "chef-hung", json={"lot_id": lot["id"], "qty_kg": "2"}), 201)
    finish = {"core_temp_c": "82", "portions_produced": portions}
    return ok(call("POST", f"/batches/{batch['id']}/finish", "chef-hung", json=finish))


def new_truck(master) -> dict:
    body = {"delivery_point_id": master["p"]["DP-X"]["id"], "service_date": TODAY, "meal_slot": "dinner"}
    return ok(call("POST", "/shipments", "chef-hung", json=body), 201)


def put_on(truck: dict, batch: dict, portions: int) -> object:
    body = {"batch_id": batch["id"], "portions": portions}
    return call("POST", f"/shipments/{truck['id']}/items", "chef-hung", json=body)


def test_receiving_that_fails_the_sensory_check_is_refused(master, document_id):
    body = receiving(master, "NCC-03", "GA", "2.5", [document_id])
    blocked(
        call("POST", "/receivings", "procurement-mai", json={**body, "sensory_ok": False}), "P1", "P1_SENSORY_FAILED"
    )
    accepted = ok(call("POST", "/receivings", "procurement-mai", json={**body, "sensory_ok": True}), 201)
    # Codes carry the business-time stamp: the day in the code is today's service day.
    assert accepted["code"].split("-")[1][:8] == TODAY.replace("-", "")


def test_a_batch_cannot_finish_with_zero_portions(master, document_id):
    batch = start_batch(master)
    lot = fresh_lot(master, document_id)
    ok(call("POST", f"/batches/{batch['id']}/inputs", "chef-hung", json={"lot_id": lot["id"], "qty_kg": "1"}), 201)
    res = call(
        "POST", f"/batches/{batch['id']}/finish", "chef-hung", json={"core_temp_c": "82", "portions_produced": 0}
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "VALIDATION_ERROR"


def test_trucks_cannot_carry_more_portions_than_the_batch_made(master, document_id):
    batch = finished_batch(master, document_id, portions=10)
    first, second = new_truck(master), new_truck(master)
    ok(put_on(first, batch, 6), 201)
    error = blocked(put_on(second, batch, 5), "P3", "P3_PORTIONS_EXCEEDED")
    finding = error["details"]["violations"][0]
    assert (finding["requested"], finding["produced"], finding["on_trucks"], finding["remaining"]) == (5, 10, 6, 4)
    ok(put_on(second, batch, 4), 201)
    # A portion taken off a truck is free again.
    ok(call("DELETE", f"/shipments/{second['id']}/items/{batch['id']}", "chef-hung"))
    ok(put_on(second, batch, 3), 201)


def test_only_an_intermediate_can_be_used_as_an_input_batch(master, document_id):
    serving = finished_batch(master, document_id, "GA-RANG")
    cooking = start_batch(master)
    body = {"input_batch_id": serving["id"], "qty_kg": "1"}
    blocked(call("POST", f"/batches/{cooking['id']}/inputs", "chef-hung", json=body), "P2", "P2_INPUT_NOT_INTERMEDIATE")
    broth = finished_batch(master, document_id, "NUOC-DUNG", portions=10)
    body = {"input_batch_id": broth["id"], "qty_kg": "1"}
    ok(call("POST", f"/batches/{cooking['id']}/inputs", "chef-hung", json=body), 201)


def test_a_failed_form3_blocks_until_it_is_recorded_again(master, document_id):
    batch = finished_batch(master, document_id, portions=10)  # under 30 portions: no sample needed
    truck = new_truck(master)
    ok(put_on(truck, batch, 10), 201)
    check = {"batch_id": batch["id"], "shipment_id": truck["id"], "portions": 10}

    def blockers() -> set[str]:
        listed = ok(call("GET", f"/shipments?day={TODAY}&meal_slot=dinner", "driver-tuan"))
        return {b["code"] for b in next(s for s in listed if s["id"] == truck["id"])["blockers"]}

    ok(call("POST", "/portion-checks", "qa-lan", json={**check, "menu_match": False}), 201)
    assert "P3_FORM3_FAILED" in blockers() and "P3_MISSING_FORM_3" not in blockers()
    blocked(call("POST", f"/shipments/{truck['id']}/dispatch", "driver-tuan"), "P3", *blockers())
    ok(call("POST", "/portion-checks", "qa-lan", json={**check, "sensory_ok": False}), 201)
    assert "P3_FORM3_FAILED" in blockers()
    ok(call("POST", "/portion-checks", "qa-lan", json=check), 201)  # the latest check decides
    assert not {"P3_FORM3_FAILED", "P3_MISSING_FORM_3"} & blockers()


def test_a_wrong_input_comes_off_and_its_kilograms_are_free_again(master, document_id):
    batch = start_batch(master)
    lot = fresh_lot(master, document_id, "20")
    wrong = ok(
        call("POST", f"/batches/{batch['id']}/inputs", "chef-hung", json={"lot_id": lot["id"], "qty_kg": "15"}), 201
    )
    again = {"lot_id": lot["id"], "qty_kg": "10"}
    blocked(call("POST", f"/batches/{batch['id']}/inputs", "chef-hung", json=again), "P2", "P2_LOT_QTY_EXCEEDED")

    assert call("DELETE", f"/batches/{batch['id']}/inputs/{wrong['id']}", "driver-tuan").status_code == 403
    assert call("DELETE", f"/batches/{batch['id']}/inputs/{wrong['id']}", "chef-hung").status_code == 204
    assert call("DELETE", f"/batches/{batch['id']}/inputs/{wrong['id']}", "chef-hung").status_code == 404
    assert ok(call("GET", f"/batches/{batch['id']}/inputs", "chef-hung")) == []
    ok(call("POST", f"/batches/{batch['id']}/inputs", "chef-hung", json=again), 201)


def test_inputs_of_a_finished_batch_cannot_be_removed(master, document_id):
    batch = finished_batch(master, document_id)
    line = ok(call("GET", f"/batches/{batch['id']}/inputs", "chef-hung"))[0]
    assert call("DELETE", f"/batches/{batch['id']}/inputs/{line['id']}", "chef-hung").status_code == 409


def test_a_batch_started_by_mistake_can_be_cancelled_once_empty(master, document_id):
    batch = start_batch(master)
    lot = fresh_lot(master, document_id)
    line = ok(
        call("POST", f"/batches/{batch['id']}/inputs", "chef-hung", json={"lot_id": lot["id"], "qty_kg": "1"}), 201
    )
    assert call("POST", f"/batches/{batch['id']}/cancel", "driver-tuan").status_code == 403
    res = call("POST", f"/batches/{batch['id']}/cancel", "chef-hung")
    assert res.status_code == 422 and "Gỡ hết nguyên liệu" in res.json()["error"]["message"]

    assert call("DELETE", f"/batches/{batch['id']}/inputs/{line['id']}", "chef-hung").status_code == 204
    assert ok(call("POST", f"/batches/{batch['id']}/cancel", "chef-hung"))["status"] == "discarded"
    assert call("POST", f"/batches/{batch['id']}/cancel", "chef-hung").status_code == 409
    finish = {"core_temp_c": "82", "portions_produced": 10}
    assert call("POST", f"/batches/{batch['id']}/finish", "chef-hung", json=finish).status_code == 409
    other = start_batch(master)
    body = {"input_batch_id": batch["id"], "qty_kg": "1"}
    assert call("POST", f"/batches/{other['id']}/inputs", "chef-hung", json=body).status_code == 409
