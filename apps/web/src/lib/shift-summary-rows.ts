// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { ShiftSummary } from "@clew/api-client";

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

/** Badge text under an AI paragraph: AI wording never replaces the table. */
export function draftBadge(aiUsed: boolean): { tone: "yellow" | "slate"; text: string } {
  return aiUsed
    ? { tone: "yellow", text: "AI viết - số liệu xem ở bảng" }
    : { tone: "slate", text: "Soạn bằng mã từ số liệu (không dùng AI)" };
}
