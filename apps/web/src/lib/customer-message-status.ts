// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { CustomerMessage } from "@clew/api-client";

type Tone = "green" | "yellow" | "red" | "slate";
type Meal = CustomerMessage["meals"][number];

/** What QA must know first about one customer's message, as one badge. */
export function messageStatus(m: CustomerMessage): { tone: Tone; text: string } {
  if (m.approved && !m.approved_shown) return { tone: "red", text: "Thông báo đã đổi - khách không còn thấy lời nhắn" };
  if (m.draft && !m.draft_current) return { tone: "yellow", text: "Bản nháp viết cho thông báo cũ - soạn lại" };
  if (m.approved_shown && m.approved === m.draft) return { tone: "green", text: "Khách đang thấy" };
  if (!m.draft) return { tone: "slate", text: "Chưa soạn" };
  if (m.draft_model === "qa") return { tone: "slate", text: "QA đã sửa - chưa duyệt" };
  if (m.draft_model === "template") return { tone: "slate", text: "Mẫu cố định (không dùng AI) - chưa duyệt" };
  return { tone: "yellow", text: "AI viết - QA phải đọc lại" };
}

/** No draft yet, or one written for an older notice. */
export const needsDraft = (m: CustomerMessage) => !m.draft || !m.draft_current;

/** A current draft that the customer does not already see. */
export const canApprove = (m: CustomerMessage) => !!m.draft && m.draft_current && !(m.approved_shown && m.approved === m.draft);

/** "Bữa trưa ngày 05/12/2026 · đã giao, bếp thu hồi · 30 suất Canh rau cải" */
export function mealLine(meal: Meal): string {
  const what = meal.action === "recall" ? "đã giao, bếp thu hồi" : "chưa giao, bếp giữ lại";
  const dishes = meal.dishes.map((d) => `${d.portions} suất ${d.dish}`).join(", ");
  return `${meal.meal.charAt(0).toUpperCase()}${meal.meal.slice(1)} ngày ${meal.date} · ${what} · ${dishes}`;
}
