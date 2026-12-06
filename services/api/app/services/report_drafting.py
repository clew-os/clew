# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Incident report DRAFT: code writes the facts, a local LLM (Ollama) writes only the prose.

Sections 2-4 (what happened, what is locked, what was done) always come from the database through
the template, so a model cannot invent them. When the model answers, it writes only the summary
(section 1) and suggested follow-ups (section 5); see report_prose.py. The output is text for QA to
edit and approve; nothing acts on it. When the model is absent, slow, malformed or names a code that
is not in the facts, the whole draft is the deterministic template.
"""

import logging
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.business_time import business_tz, utcnow
from app.core.settings import get_settings
from app.models.incident import Complaint, Incident, IncidentComplaint, Lock
from app.models.kitchen_and_customers import DeliveryPoint
from app.services.incident_view import affected_shipments
from app.services.lineage_presenter import present
from app.services.lineage_query import LineageResult, NodeRef
from app.services.report_prose import MEAL_VI, STATUS_VI, TARGET_VI, ProseUnavailable, prompt_sha256, write_prose

log = logging.getLogger("clew.report")

SUMMARY, EVENTS, SCOPE, MEASURES, FOLLOW_UPS = (
    "1. Tóm tắt",
    "2. Diễn biến",
    "3. Khoanh vùng",
    "4. Biện pháp đã thực hiện",
    "5. Việc QA cần bổ sung",
)
REQUIRED_FOLLOW_UP = "Kết quả kiểm nghiệm mẫu lưu; xác nhận nguyên nhân; biện pháp khắc phục với nhà cung cấp."


def build_facts(session: Session, incident: Incident) -> dict:
    complaints = session.execute(
        select(Complaint, DeliveryPoint.name)
        .join(IncidentComplaint)
        .join(DeliveryPoint, DeliveryPoint.id == Complaint.delivery_point_id)
        .where(IncidentComplaint.incident_id == incident.id)
        .order_by(Complaint.created_at)
    ).all()
    locks = session.scalars(select(Lock).where(Lock.incident_id == incident.id)).all()
    nodes = {NodeRef(lock.target_type, lock.target_id): 0 for lock in locks}
    labels = {n["id"]: n["label"] for n in present(session, LineageResult(nodes))["nodes"]}
    shipments = affected_shipments(session, incident, list(locks))
    return {
        "as_of": utcnow().isoformat(),  # the report describes the state at this moment
        "incident": {
            "code": incident.code,
            "title": incident.title,
            "status": incident.status,
            "opened_at": incident.opened_at.isoformat(),
            "opened_by": incident.opened_by,
        },
        "complaints": [  # counts only: customer free text never reaches the report or the model
            {
                "point": point,
                "service_date": c.service_date.isoformat(),
                "meal_slot": c.meal_slot,
                "affected_count": c.affected_count,
            }
            for c, point in complaints
        ],
        "locked": [
            {"type": lock.target_type, "label": labels.get(lock.target_id, str(lock.target_id)), "active": lock.active}
            for lock in locks
        ],
        "shipments_held": [s["code"] for s in shipments if s["status"] == "held"],
        "shipments_disposed": [s["code"] for s in shipments if s["status"] == "disposed"],
        "shipments_recalled": [s["code"] for s in shipments if s["status"] in ("dispatched", "delivered")],
    }


def template_sections(facts: dict) -> dict[str, list[str]]:
    """Every section from the facts alone: the same incident always gives the same text."""
    i, complaints = facts["incident"], facts["complaints"]
    held, recalled = facts["shipments_held"], facts["shipments_recalled"]
    disposed = facts.get("shipments_disposed", [])
    measures = [
        *([f"tạm giữ {len(held)} chuyến chưa xuất"] if held else []),
        *([f"hủy {len(disposed)} chuyến chưa xuất"] if disposed else []),
        *([f"gửi thông báo thu hồi cho {len(recalled)} chuyến đã giao"] if recalled else []),
    ]
    affected = sum(c["affected_count"] for c in complaints)
    return {
        SUMMARY: [
            f"Ghi nhận {len(complaints)} phản ánh với tổng {affected} người có triệu chứng. "
            f"Trạng thái hiện tại: {STATUS_VI.get(i['status'], i['status'])}."
        ],
        EVENTS: [
            f"- {c['service_date']}, {MEAL_VI.get(c['meal_slot'], c['meal_slot'])}: "
            f"{c['point']} báo {c['affected_count']} người."
            for c in complaints
        ]
        or ["- Chưa có phản ánh."],
        SCOPE: [
            f"- Đã khóa {TARGET_VI.get(x['type'], x['type'])}: {x['label']}" + ("" if x["active"] else " (đã gỡ khóa)")
            for x in facts["locked"]
        ]
        or ["- Chưa khóa gì."],
        MEASURES: [
            f"- {'; '.join(measures).capitalize()}." if measures else "- Chưa có chuyến nào bị giữ, hủy hay thu hồi."
        ],
        FOLLOW_UPS: [f"- {REQUIRED_FOLLOW_UP}"],
    }


def as_of_line(facts: dict) -> str | None:
    """ "Tình trạng tính đến 16:05 06/12/2026" in business time; None when the facts carry no timestamp."""
    if not facts.get("as_of"):
        return None
    moment = datetime.fromisoformat(facts["as_of"]).astimezone(business_tz())
    return f"Tình trạng tính đến {moment:%H:%M %d/%m/%Y}."


def render(facts: dict, sections: dict[str, list[str]], note: str | None = None) -> str:
    i = facts["incident"]
    lines = [f"BÁO CÁO NHÁP — {i['code']}: {i['title']}", *filter(None, [as_of_line(facts), note])]
    for heading, body in sections.items():
        lines += ["", heading, *body]
    return "\n".join(lines)


def template_report(facts: dict) -> str:
    return render(facts, template_sections(facts))


def draft_report(facts: dict) -> tuple[str, str, str]:
    """Returns (text, model, prompt_sha256). Falls back to the template on any model problem."""
    s = get_settings()
    sections = template_sections(facts)
    sha = prompt_sha256(facts)
    try:
        summary, follow_ups = write_prose(facts, s)
    except ProseUnavailable as exc:
        log.warning("LLM draft unavailable (%s); using the template", exc)
        return render(facts, sections), "template", sha
    sections = {  # the counts line of section 1 stays the template's; the model adds prose under it
        SUMMARY: [*sections[SUMMARY], f"{summary} (AI soạn)"],
        **{k: sections[k] for k in (EVENTS, SCOPE, MEASURES)},
        FOLLOW_UPS: [*(f"- {x} (AI gợi ý)" for x in follow_ups), f"- {REQUIRED_FOLLOW_UP}"],
    }
    note = f"Mục 2-4 lấy nguyên từ dữ liệu Clew. Phần ghi AI do mô hình {s.llm_model} soạn: QA phải kiểm tra."
    return render(facts, sections, note), s.llm_model, sha
