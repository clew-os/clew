// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { ComplaintParseResult } from "@clew/api-client";

/** The form fields "AI điền sẵn" may fill. */
export type AiField = "point" | "day" | "slot" | "affected";

export interface AiFill {
  point?: string;
  day?: string;
  slot?: ComplaintParseResult["meal_slot"];
  affected?: string;
  /** Fields that now hold an AI suggestion, so the form can badge them until the user edits them. */
  filled: AiField[];
  /** Vietnamese names of what the model could not fill, for the hint under the button. */
  missing: string[];
}

const MISSING_LABELS_VI: Readonly<Record<string, string>> = {
  delivery_point_id: "điểm giao",
  service_date: "ngày phục vụ",
  meal_slot: "bữa ăn",
  affected_count: "số người bị ảnh hưởng",
};

/** Turn the server's validated suggestion into form values; null fields stay for the user to type. */
export function toAiFill(result: ComplaintParseResult, knownPointIds: readonly string[]): AiFill {
  const fill: AiFill = { filled: [], missing: result.missing_fields.map((f) => MISSING_LABELS_VI[f] ?? f) };
  // The list on screen may be older than the server's: never select an option that does not exist.
  if (result.delivery_point_id && knownPointIds.includes(result.delivery_point_id)) {
    fill.point = result.delivery_point_id;
    fill.filled.push("point");
  } else if (result.delivery_point_id) {
    fill.missing.push(MISSING_LABELS_VI.delivery_point_id as string);
  }
  if (result.service_date) {
    fill.day = result.service_date;
    fill.filled.push("day");
  }
  if (result.meal_slot) {
    fill.slot = result.meal_slot;
    fill.filled.push("slot");
  }
  if (result.affected_count !== null && result.affected_count !== undefined) {
    fill.affected = String(result.affected_count);
    fill.filled.push("affected");
  }
  return fill;
}

/** Fields still marked as AI-filled after the user edited `edited`. */
export function withoutAiMark(filled: readonly AiField[], edited: AiField): AiField[] {
  return filled.filter((f) => f !== edited);
}
