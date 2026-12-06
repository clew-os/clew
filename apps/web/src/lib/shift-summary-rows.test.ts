// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { OpenItems, ShiftSummary } from "@clew/api-client";
import { describe, expect, it } from "vitest";
import { type OpenItemSection, blockRows, openItemSections, summaryRows } from "./shift-summary-rows";

const summary: ShiftSummary = {
  date: "2026-12-06",
  receipts: 3,
  lots_received: 9,
  receipts_refused: 1,
  batches_started: 6,
  batches_finished: 5,
  samples_stored: 5,
  trucks_dispatched: 4,
  trucks_held: 0,
  trucks_disposed: 0,
  blocks_total: 4,
  blocks: [
    { reason_code: "P1_TEMP_OUT_OF_RANGE", label: "Nhiệt độ hàng nhận vượt ngưỡng", count: 3 },
    { reason_code: "P3_SAMPLE_MISSING", label: "Chưa lưu mẫu", count: 1 },
  ],
  incidents_opened: 1,
  incidents_contained: 0,
  incidents_closed: 0,
  coldchain_alerts: 2,
};

describe("summaryRows", () => {
  it("shows the server numbers unchanged", () => {
    const rows = summaryRows(summary);
    expect(rows.find((r) => r.label === "Phiếu nhận")?.value).toBe(3);
    expect(rows.find((r) => r.label === "Cảnh báo nhiệt độ")?.value).toBe(2);
    expect(rows).toHaveLength(13);
  });

  it("flags only the rows that need the director's attention", () => {
    const flagged = summaryRows(summary).filter((r) => r.attention).map((r) => r.label);
    expect(flagged).toEqual(["Lần nhận bị từ chối do quy tắc", "Sự cố mở mới", "Cảnh báo nhiệt độ"]);
  });
});

describe("blockRows", () => {
  it("lists blocks with Vietnamese labels", () => {
    expect(blockRows(summary)).toEqual([
      { label: "Nhiệt độ hàng nhận vượt ngưỡng", count: 3 },
      { label: "Chưa lưu mẫu", count: 1 },
    ]);
    expect(blockRows({ ...summary, blocks: [] })).toEqual([]);
  });
});

const NOW = "2026-12-06T03:00:00Z";
const empty = { total: 0, items: [] };
const open: OpenItems = {
  incidents: {
    total: 1,
    items: [{ id: "i1", code: "INC-1", title: "Đau bụng", opened_at: NOW, stage: "not_locked", stage_label: "Chưa khóa nghi vấn" }],
  },
  unacknowledged_notices: empty,
  held_trucks: { total: 3, items: [{ code: "SH-1", service_date: "2026-12-06", meal_slot: "lunch", delivery_point: "Trường A" }] },
  open_coldchain_alerts: empty,
  open_complaints: {
    total: 1,
    items: [{ code: "KN-1", delivery_point: "Trường B", created_at: NOW, sla_due_at: NOW, sla_breached: true }],
  },
};

describe("openItemSections", () => {
  const sections = openItemSections(open, (iso) => `@${iso}`);
  const sec = (i: number) => sections[i] as OpenItemSection;

  it("makes one section per list with the server total", () => {
    expect(sections.map((s) => s.total)).toEqual([1, 0, 3, 0, 1]);
    expect(sections.map((s) => s.rows.length)).toEqual([1, 0, 1, 0, 1]);
  });

  it("links incidents to their detail page and shows the stage", () => {
    expect(sec(0).rows[0]!.href).toBe("/ops/incidents/i1");
    expect(sec(0).rows[0]!.text).toContain("Chưa khóa nghi vấn");
  });

  it("says when the list was cut at the cap", () => {
    expect(sec(2).more).toBe("Còn 2 mục nữa, chưa hiện hết.");
    expect(sec(0).more).toBeUndefined();
  });

  it("marks a breached complaint SLA", () => {
    expect(sec(4).rows[0]!).toMatchObject({ late: true });
    expect(sec(4).rows[0]!.text).toContain("(quá hạn)");
  });
});
