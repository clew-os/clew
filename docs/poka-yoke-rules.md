<!--
SPDX-FileCopyrightText: The Clew Authors
SPDX-License-Identifier: Apache-2.0
-->

# Poka-yoke rules

A wrong step is not warned about after the fact; it is **impossible**. The
P1–P4 rules are pure functions in `services/api/app/rules/`: each receives a
snapshot and the thresholds and returns blocking violations and non-blocking
warnings. The lock guards (`services/api/app/services/lock_guard.py`) and the
four-eyes close (`services/api/app/services/incident_service.py`) apply the
incident rules. The API answers `422` with every violation at once, and logs
each block in `poka_yoke_event`.

```json
{"error": {"code": "P1_SUPPLIER_CERT_EXPIRED", "rule": "P1", "message": "Blocked by Poka-yoke rule P1",
           "details": {"violations": [{"rule": "P1", "code": "P1_SUPPLIER_CERT_EXPIRED", "supplier": "NCC-06"}],
                       "warnings": []},
           "request_id": "…"}}
```

There is no switch to turn a rule off at runtime and no API that writes
thresholds. Changing a threshold is a reviewed migration or seed change.

## Basis of each threshold

Every threshold carries its basis so screens can show *why*:

| basis_type | Meaning |
|---|---|
| `law` | Binding legal text, verified |
| `guidance` | Official guidance (e.g. Quyết định 1246/QĐ-BYT), pending verification of current validity |
| `field` | Values used by interviewed kitchens (anonymised) |
| `internal` | Company policy, no external source yet |

| Code | Default | Unit | Basis type |
|---|---|---|---|
| `receiving_chilled_max_c` | 4 | °C | internal |
| `receiving_frozen_max_c` | -18 | °C | internal |
| `core_temp_min_c` | 75 | °C | internal |
| `dispatch_hold_max_min` | 120 | min | internal |
| `sample_min_solid_g` / `sample_min_liquid_ml` | 100 / 150 | g / ml | guidance |
| `sample_required_min_portions` | 30 | portions | guidance |
| `sample_retention_h` | 24 | h | guidance |
| `cert_warn_days` | 30 | days | internal |

Defaults are the seed values (`services/api/app/seed/master-data.yaml`).

## Rules

### P1 — Goods receipt (Mẫu 1)
| Code | Blocks when |
|---|---|
| `P1_MISSING_DOCUMENTS` | No delivery document attached |
| `P1_SUPPLIER_BLOCKED` | Supplier is blocked, or locked by an open incident |
| `P1_SUPPLIER_CERT_EXPIRED` | No food-safety certificate valid today |
| `P1_TEMP_OUT_OF_RANGE` | A chilled/frozen line is above its limit, or has no temperature |
| `P1_SENSORY_FAILED` | The sensory check (colour, smell, packaging) was not passed: the goods go back to the supplier |
| `P1_SUPPLIER_CERT_EXPIRING` | *Warning*: certificate expires within `cert_warn_days` |

### P2 — Cooking (Mẫu 2)
| Code | Blocks when |
|---|---|
| `P2_MISSING_TIMESTAMPS` | Start or finish time missing, or finish before start |
| `P2_MISSING_INPUTS` | Finish with no input recorded (traceability) |
| `P2_CORE_TEMP_BELOW_MIN` | Core temperature below `core_temp_min_c`, or not recorded |
| `P2_INPUT_LOCKED` | An input, or anything upstream of the batch, is locked by an incident; also when the lineage cannot be walked (fail closed) |
| `P2_LOT_QTY_EXCEEDED` | An input takes more from a lot than is left of it (received minus what other inputs already used) |
| `P2_INTERMEDIATE_QTY_EXCEEDED` | Same for an intermediate batch (a dish with `portion_size_g: 0`, e.g. a broth, produced in kg) |
| `P2_INPUT_NOT_INTERMEDIATE` | The source batch is a dish served in portions; only intermediates go into other batches |

An input batch (e.g. a broth) must be another finished batch cooked for the
same service day, otherwise `409`: cooked food is not carried over to another day.

### P3 — Dispatch
| Code | Blocks when |
|---|---|
| `P3_MISSING_FORM_1` | A lot behind a batch lacks an accepted receiving with documents |
| `P3_MISSING_FORM_2` | A batch on the truck is not finished |
| `P3_MISSING_FORM_3` | No portion check (Mẫu 3) for a batch on this shipment |
| `P3_FORM3_FAILED` | The latest Mẫu 3 for that batch on this shipment has "Đúng thực đơn" or "Cảm quan đạt" unticked; record a new one |
| `P3_PORTIONS_EXCEEDED` | Adding a batch to a truck asks for more portions than the batch has left (produced minus what is on any truck, whatever its status) |
| `P3_DISH_NOT_IN_MENU` | The dish is not on that customer's menu for that meal; an intermediate (`portion_size_g: 0`) is refused when it is put on a truck |
| `P3_HOLD_TIME_EXCEEDED` | Cooked more than `dispatch_hold_max_min` ago |
| `P3_SAMPLE_MISSING` | Meal of `sample_required_min_portions`+ portions without a retained sample |
| `P3_SHIPMENT_HELD` / `P3_UPSTREAM_LOCKED` | Shipment held, or anything upstream locked by an incident |
| `P3_LINEAGE_TRUNCATED` | Lineage could not be walked completely (fail closed) |
| `P3_SHIPMENT_EMPTY` | Nothing on the truck |
| `P3_SHIPMENT_DISPOSED` | The shipment was disposed of; it can never be dispatched |

Closing an incident releases its locks but **does not** release held shipments:
the food on them was part of a recall. **Held food is never released.**
P3 limits hot-holding of cooked food to `dispatch_hold_max_min` (120 minutes),
so by the time an incident closes the held food is past its limit and must be
destroyed. QA records that with
`POST /api/v1/shipments/{shipment_id}/dispose` and a required reason (max 500
characters): status `held → disposed`, audited as `shipment.disposed`, allowed
whether or not the incident is already closed. Only a `held` shipment can be
disposed (otherwise `409 CONFLICT`); a disposed shipment never goes back to
`held` or `ready` and never dispatches (`P3_SHIPMENT_DISPOSED`). Disposal does
not change what the customer must do: the recall notice keeps the `hold`
action and needs no new acknowledgement. Plan a new shipment with freshly
cooked food instead. A disposed shipment lists `P3_SHIPMENT_DISPOSED` in its
`blockers`, takes no Mẫu 3 (`POST /portion-checks` is refused with the same
code; a held truck is refused with `P3_SHIPMENT_HELD`, one that has left with `409`), and the customer portal shows "Không giao - đã hủy tại bếp" (a held one shows "Không giao - đang
giữ tại bếp"; either way the meal will not arrive).

Disposal stays allowed while the incident is still open. The legal evidence is
the retained sample (P4, kept 24 h), not the held food: if the health authority
asks for more, QA takes extra samples from the held food **before** recording
its disposal.

`GET /api/v1/shipments` shows each open shipment's current blockers, so the
dispatch screen can explain what is missing before anyone presses the button.

### P4 — Retained samples
| Code | Blocks when |
|---|---|
| `P4_SAMPLE_UNDER_MINIMUM` | Less than 100 g (solid) / 150 ml (liquid) |
| `P4_DISCARD_BEFORE_RETENTION` | Before `max(stored_at, meal_end_at) + 24 h` |
| `P4_DISCARD_DURING_INCIDENT` | The batch is locked, suspected, or its service day is under an open incident |

### P5 — Four-eyes incident close
| Code | Blocks when |
|---|---|
| `P5_SAME_PERSON` | The approver is the person who requested the close (`422`) |
| `P5_REPORT_NOT_APPROVED` | A close is requested before the incident report is approved (`422`) |

So the order is: draft and approve the report (it states the time it describes), then request
the close. The approval is withdrawn (audited as `incident.report_reopened`, the old text stays
as the draft) when more suspects are locked, more complaints are attached, or the approver
rejects the close: QA updates the report and approves it again. An approver cannot approve a
pending request while the report is reopened (`P5_REPORT_NOT_APPROVED`). Requesting a close needs `qa`; approving or rejecting needs `approver`, and a rejection
needs a note, which the QA sees before asking again. These
state conflicts are `409`, not rule violations: `CLOSE_REQUEST_PENDING` (a
request is already open), `INCIDENT_CLOSED`, and `CONFLICT` (request already decided).

### P6 — Complaint answer deadline (flag, not a block)
A worker sweep every 30 s sets `complaint.sla_breached` once `sla_due_at` has
passed, and writes a `complaint.sla_breached` audit event. There is no reason
code. The deadline comes from the customer profile (`sla_hours`; 24 for schools
and 12 for the factory in the demo) or from `COMPLAINT_SLA_OVERRIDE_MINUTES`.

## Who may do what

| Step | Roles |
|---|---|
| Receiving | `procurement`, `qa` |
| Start batch, add input, finish | `chef` |
| Remove an input from a batch still cooking (not when it or anything upstream is locked); cancel a batch started by mistake (no inputs left) | `chef` |
| Store sample | `chef`, `qa` |
| Discard sample | `qa` |
| Portion check (Mẫu 3) | `qa`, `chef` |
| Create shipment, dispatch | `chef`, `driver` |
| Delete an empty shipment that has not left and is not held | `chef`, `driver` |
| Add batch to shipment; take it off again before the truck leaves (not when held) | `chef` |
| Record disposal of a held shipment | `qa` |
| Complaint intake (internal channel), "AI điền sẵn" | `cskh`, `qa` |
| Open incident (from a cluster card or from one complaint), attach open complaints to it, confirm suspects (lock), request close | `qa` |
| Suspect candidates of an incident | `qa`, `approver` |
| Incident report: draft, edit, approve | `qa` |
| Message to each notified customer (one per notice): draft, edit, approve | `qa` |
| Shift summary ("Tóm tắt ca": day figures, open items) | `director`, `qa`, `approver` |
| Approve or reject close request | `approver` |
| Cold-chain alert: acknowledge | `qa` |
| Recall drill | `qa`, `director` |
| Audit head and verify | `qa`, `director`, `approver` |
| Customers' complaint photos (ids in complaint lists and incident detail, and the file itself) | `cskh`, `qa`, `approver`; others get the complaint without its photo ids, and `404` on the file |
| Any other internal read (master data, lineage, shipments, samples) | any internal role |

The meal checklist `GET /api/v1/meal-services/{day}/{meal_slot}/status`
(menu → received → cooked → samples → Mẫu 3 → dispatched) is computed from
data; the kitchen flow has no BPMN process.
