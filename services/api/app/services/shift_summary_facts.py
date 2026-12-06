# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Facts of one business day for the director: plain counts computed from the database.

Everything here is a SQL count over [00:00, 24:00) in the business time zone. No model is involved.
"""

from datetime import date, time, timedelta

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.core.business_time import local_datetime
from app.models.coldchain import ColdChainAlert
from app.models.cooking import CookingBatch, RetainedSample
from app.models.incident import Incident
from app.models.platform import AuditEvent
from app.models.rules import PokaYokeEvent
from app.models.shipment import Shipment
from app.models.supplier_and_lots import IngredientLot, Receiving

# Short Vietnamese label for every blocking reason code the rules can log (a unit test keeps this complete).
REASON_LABEL_VI = {
    "P1_MISSING_DOCUMENTS": "Nhận hàng thiếu chứng từ",
    "P1_SUPPLIER_BLOCKED": "Nhà cung cấp đang bị chặn",
    "P1_SUPPLIER_CERT_EXPIRED": "Nhà cung cấp hết hạn giấy chứng nhận",
    "P1_TEMP_OUT_OF_RANGE": "Nhiệt độ hàng nhận vượt ngưỡng",
    "P1_SENSORY_FAILED": "Hàng nhận không đạt cảm quan",
    "P2_MISSING_TIMESTAMPS": "Mẻ nấu thiếu giờ bắt đầu hoặc kết thúc",
    "P2_MISSING_INPUTS": "Mẻ nấu chưa ghi nguyên liệu",
    "P2_CORE_TEMP_BELOW_MIN": "Nhiệt độ tâm món chưa đạt",
    "P2_INPUT_LOCKED": "Dùng nguyên liệu hoặc mẻ đang bị khóa",
    "P2_LOT_QTY_EXCEEDED": "Dùng quá số lượng còn của lô",
    "P2_INTERMEDIATE_QTY_EXCEEDED": "Dùng quá số lượng còn của bán thành phẩm",
    "P2_INPUT_NOT_INTERMEDIATE": "Dùng món bán theo suất làm nguyên liệu",
    "P3_MISSING_FORM_1": "Xuất hàng thiếu Mẫu 1",
    "P3_MISSING_FORM_2": "Xuất hàng thiếu Mẫu 2",
    "P3_MISSING_FORM_3": "Xuất hàng thiếu Mẫu 3",
    "P3_FORM3_FAILED": "Mẫu 3 không đạt",
    "P3_PORTIONS_EXCEEDED": "Đưa lên xe quá số suất còn của mẻ",
    "P3_DISH_NOT_IN_MENU": "Món không có trong thực đơn",
    "P3_HOLD_TIME_EXCEEDED": "Quá thời gian giữ món",
    "P3_SAMPLE_MISSING": "Chưa lưu mẫu",
    "P3_UPSTREAM_LOCKED": "Nguyên liệu hoặc mẻ nguồn đang bị khóa",
    "P3_SHIPMENT_HELD": "Chuyến xe đang bị giữ",
    "P3_LINEAGE_TRUNCATED": "Truy vết nguồn gốc chưa đầy đủ",
    "P3_SHIPMENT_EMPTY": "Chuyến xe chưa có món nào",
    "P3_SHIPMENT_DISPOSED": "Chuyến xe đã hủy",
    "P4_SAMPLE_UNDER_MINIMUM": "Mẫu lưu dưới mức tối thiểu",
    "P4_DISCARD_BEFORE_RETENTION": "Hủy mẫu trước hạn lưu",
    "P4_DISCARD_DURING_INCIDENT": "Hủy mẫu khi đang có sự cố",
    "P5_SAME_PERSON": "Người đề nghị đóng sự cố tự duyệt",
    "P5_REPORT_NOT_APPROVED": "Đề nghị đóng sự cố khi báo cáo chưa được phê duyệt",
}


def day_bounds(day: date):
    """UTC instants of 00:00 and the next 00:00 of a business day."""
    return local_datetime(day, time.min), local_datetime(day + timedelta(days=1), time.min)


def _count(session: Session, column, *where) -> int:
    return session.scalar(select(func.count(column)).where(*where)) or 0


def build_summary_facts(session: Session, day: date) -> dict:
    start, end = day_bounds(day)

    def within(column):
        return column >= start, column < end

    blocks = session.execute(
        select(PokaYokeEvent.reason_code, func.count())
        .where(*within(PokaYokeEvent.at))
        .group_by(PokaYokeEvent.reason_code)
        .order_by(func.count().desc(), PokaYokeEvent.reason_code)
    ).all()
    return {
        "date": day.isoformat(),
        "receipts": _count(session, Receiving.id, *within(Receiving.received_at)),
        "lots_received": _count(session, IngredientLot.id, *within(IngredientLot.created_at)),
        # A refused receipt saves nothing; its blocks are logged in one transaction, so they share one timestamp.
        "receipts_refused": _count(
            session,
            distinct(PokaYokeEvent.at),
            PokaYokeEvent.rule == "P1",
            PokaYokeEvent.entity_type == "receiving",
            *within(PokaYokeEvent.at),
        ),
        "batches_started": _count(session, CookingBatch.id, *within(CookingBatch.started_at)),
        "batches_finished": _count(session, CookingBatch.id, *within(CookingBatch.finished_at)),
        "samples_stored": _count(session, RetainedSample.id, *within(RetainedSample.stored_at)),
        "trucks_dispatched": _count(session, Shipment.id, *within(Shipment.dispatched_at)),
        "trucks_disposed": _count(session, Shipment.id, *within(Shipment.disposed_at)),
        # Held has no event time of its own: trucks of this service day that are held right now.
        "trucks_held": _count(session, Shipment.id, Shipment.service_date == day, Shipment.status == "held"),
        "blocks_total": sum(n for _, n in blocks),
        "blocks": [{"reason_code": c, "label": REASON_LABEL_VI.get(c, c), "count": n} for c, n in blocks],
        "incidents_opened": _count(session, Incident.id, *within(Incident.opened_at)),
        "incidents_contained": _count(
            session, distinct(AuditEvent.entity_id), AuditEvent.action == "lock.applied", *within(AuditEvent.at)
        ),
        "incidents_closed": _count(session, Incident.id, *within(Incident.closed_at)),
        "coldchain_alerts": _count(session, ColdChainAlert.id, *within(ColdChainAlert.opened_at)),
    }
