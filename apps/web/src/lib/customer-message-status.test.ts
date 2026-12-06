// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { CustomerMessage } from "@clew/api-client";
import { describe, expect, it } from "vitest";
import { canApprove, mealLine, messageStatus, needsDraft } from "./customer-message-status";

const meal: CustomerMessage["meals"][number] = {
  date: "05/12/2026",
  meal: "bữa trưa",
  action: "recall",
  dishes: [{ dish: "Canh rau cải", portions: 30 }],
};
const base: CustomerMessage = {
  notice_id: "n1",
  delivery_point: "Trường DEMO A - nhà ăn bán trú",
  customer: "Trường Tiểu học DEMO A",
  acknowledged_at: null,
  meals: [meal],
  draft: null,
  draft_model: null,
  content_basis: "b".repeat(64),
  draft_current: false,
  approved: null,
  approved_by: null,
  approved_at: null,
  approved_shown: false,
};
const drafted = { ...base, draft: "Kính gửi…", draft_model: "qwen3:4b-q4_K_M", draft_current: true };
const shown = { ...drafted, approved: "Kính gửi…", approved_by: "qa-lan", approved_at: "2026-12-06T10:00:00Z", approved_shown: true };

describe("customer message status", () => {
  it("nothing drafted: draft it, nothing to approve", () => {
    expect(messageStatus(base).text).toBe("Chưa soạn");
    expect(needsDraft(base)).toBe(true);
    expect(canApprove(base)).toBe(false);
  });

  it("AI draft waits for QA", () => {
    expect(messageStatus(drafted)).toEqual({ tone: "yellow", text: "AI viết - QA phải đọc lại" });
    expect(messageStatus({ ...drafted, draft_model: "template" }).text).toContain("Mẫu cố định");
    expect(messageStatus({ ...drafted, draft_model: "qa" }).text).toContain("QA đã sửa");
    expect(canApprove(drafted)).toBe(true);
  });

  it("approved and current: the customer sees it, nothing more to approve", () => {
    expect(messageStatus(shown)).toEqual({ tone: "green", text: "Khách đang thấy" });
    expect(canApprove(shown)).toBe(false);
    expect(canApprove({ ...shown, draft: "Bản sửa mới" })).toBe(true);
  });

  it("notice changed: red if the customer lost its message, and the old draft must be redone", () => {
    const changed = { ...shown, approved_shown: false, draft_current: false };
    expect(messageStatus(changed).tone).toBe("red");
    expect(messageStatus({ ...drafted, draft_current: false }).text).toContain("soạn lại");
    expect(needsDraft(changed)).toBe(true);
    expect(canApprove(changed)).toBe(false);
  });

  it("meal line says what happened to which dishes", () => {
    expect(mealLine(meal)).toBe("Bữa trưa ngày 05/12/2026 · đã giao, bếp thu hồi · 30 suất Canh rau cải");
    expect(mealLine({ ...meal, action: "hold" })).toContain("chưa giao, bếp giữ lại");
  });
});
