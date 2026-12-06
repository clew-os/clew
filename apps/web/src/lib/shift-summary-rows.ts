// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { type OpenItems, type ShiftSummary, plainNumber } from "@clew/api-client";
import { formatServiceDate } from "./format-date-vi";
import { mealSlotLabel } from "./labels-vi";

export interface SummaryRow {
  area: string;
  label: string;
  value: number;
  /** Something the director should look at (a block, an incident, a cold-chain alert). */
  attention: boolean;
}

/** The facts table, in reading order. Every number comes from the server; nothing is computed here. */
export function summaryRows(s: ShiftSummary): SummaryRow[] {
  const row = (area: string, label: string, value: number, attention = false): SummaryRow => ({ area, label, value, attention });
  return [
    row("Nhận hàng", "Phiếu nhận", s.receipts),
    row("Nhận hàng", "Lô nhập kho", s.lots_received),
    row("Nhận hàng", "Lần nhận bị từ chối do quy tắc", s.receipts_refused, s.receipts_refused > 0),
    row("Chế biến", "Mẻ bắt đầu nấu", s.batches_started),
    row("Chế biến", "Mẻ nấu xong", s.batches_finished),
    row("Lưu mẫu", "Mẫu đã lưu", s.samples_stored),
    row("Xuất hàng", "Chuyến xe đã xuất", s.trucks_dispatched),
    row("Xuất hàng", "Chuyến xe đang bị giữ (ngày phục vụ này)", s.trucks_held, s.trucks_held > 0),
    row("Xuất hàng", "Chuyến xe đã hủy", s.trucks_disposed, s.trucks_disposed > 0),
    row("Sự cố", "Sự cố mở mới", s.incidents_opened, s.incidents_opened > 0),
    row("Sự cố", "Sự cố đã khoanh vùng", s.incidents_contained, s.incidents_contained > 0),
    row("Sự cố", "Sự cố đã đóng", s.incidents_closed),
    row("Kho lạnh", "Cảnh báo nhiệt độ", s.coldchain_alerts, s.coldchain_alerts > 0),
  ];
}

/** Reason-code rows, biggest first (the server sorts; ties keep their order). */
export function blockRows(s: ShiftSummary): { label: string; count: number }[] {
  return s.blocks.map((b) => ({ label: b.label, count: b.count }));
}

export interface OpenItemRow {
  key: string;
  text: string;
  /** Set when the row opens a screen (incidents only). */
  href?: string;
  /** Past its SLA: shown in red. */
  late?: boolean;
}

export interface OpenItemSection {
  title: string;
  total: number;
  rows: OpenItemRow[];
  /** Said when the server cut the list at its cap. */
  more?: string;
}

/** One section per list, all text built from server fields; `when` formats an ISO time in the business zone. */
export function openItemSections(o: OpenItems, when: (iso: string) => string): OpenItemSection[] {
  const section = <T>(title: string, page: { total: number; items: T[] }, row: (x: T, i: number) => OpenItemRow): OpenItemSection => ({
    title,
    total: page.total,
    rows: page.items.map(row),
    more: page.total > page.items.length ? `Còn ${page.total - page.items.length} mục nữa, chưa hiện hết.` : undefined,
  });
  return [
    section("Sự cố chưa đóng", o.incidents, (x) => ({
      key: x.id,
      text: `${x.code} - ${x.title} (mở ${when(x.opened_at)}): ${x.stage_label}`,
      href: `/ops/incidents/${x.id}`,
    })),
    section("Thông báo thu hồi chưa được khách xác nhận", o.unacknowledged_notices, (x, i) => ({
      key: `${x.incident_code}-${i}`,
      text: `${x.incident_code}: ${x.delivery_point} (${x.customer_org}), gửi ${when(x.issued_at)}`,
    })),
    section("Chuyến xe đang bị giữ", o.held_trucks, (x) => ({
      key: x.code,
      text: `${x.code} - ${x.delivery_point}, ${mealSlotLabel(x.meal_slot)} ngày ${formatServiceDate(x.service_date)}`,
    })),
    section("Cảnh báo nhiệt độ đang mở", o.open_coldchain_alerts, (x) => ({
      key: `${x.asset_code}-${x.opened_at}`,
      text: `${x.asset_name} (${x.asset_code}): cao nhất ${plainNumber(x.max_temp_c)} °C, từ ${when(x.opened_at)}`,
    })),
    section("Phản ánh chưa gắn vào sự cố", o.open_complaints, (x) => ({
      key: x.code,
      text: `${x.code} - ${x.delivery_point}, nhận ${when(x.created_at)}, hạn xử lý ${when(x.sla_due_at)}${x.sla_breached ? " (quá hạn)" : ""}`,
      late: x.sla_breached,
    })),
  ];
}
