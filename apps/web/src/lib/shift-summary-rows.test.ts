// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { ShiftSummary } from "@clew/api-client";
import { describe, expect, it } from "vitest";
import { blockRows, draftBadge, summaryRows } from "./shift-summary-rows";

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

describe("blockRows and draftBadge", () => {
  it("lists blocks with Vietnamese labels", () => {
    expect(blockRows(summary)).toEqual([
      { label: "Nhiệt độ hàng nhận vượt ngưỡng", count: 3 },
      { label: "Chưa lưu mẫu", count: 1 },
    ]);
    expect(blockRows({ ...summary, blocks: [] })).toEqual([]);
  });

  it("badges AI text and says plainly when no AI was used", () => {
    expect(draftBadge(true)).toEqual({ tone: "yellow", text: "AI viết - số liệu xem ở bảng" });
    expect(draftBadge(false).text).toContain("không dùng AI");
  });
});
