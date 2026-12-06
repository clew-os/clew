// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { ComplaintParseResult } from "@clew/api-client";
import { describe, expect, it } from "vitest";
import { toAiFill, withoutAiMark } from "./complaint-ai-fill";

const result = (over: Partial<ComplaintParseResult>): ComplaintParseResult => ({
  delivery_point_id: null,
  service_date: null,
  meal_slot: null,
  affected_count: null,
  missing_fields: [],
  model: "qwen3:4b-q4_K_M",
  ai_used: true,
  ...over,
});

describe("toAiFill", () => {
  it("fills every field the server returned and marks them", () => {
    const fill = toAiFill(
      result({ delivery_point_id: "p1", service_date: "2026-12-05", meal_slot: "lunch", affected_count: 12 }),
      ["p1", "p2"],
    );
    expect(fill).toMatchObject({ point: "p1", day: "2026-12-05", slot: "lunch", affected: "12", missing: [] });
    expect(fill.filled).toEqual(["point", "day", "slot", "affected"]);
  });

  it("leaves unfilled fields alone and names them in Vietnamese", () => {
    const fill = toAiFill(
      result({ service_date: "2026-12-05", missing_fields: ["delivery_point_id", "meal_slot", "affected_count"] }),
      ["p1"],
    );
    expect(fill.filled).toEqual(["day"]);
    expect(fill.point).toBeUndefined();
    expect(fill.missing).toEqual(["điểm giao", "bữa ăn", "số người bị ảnh hưởng"]);
  });

  it("never selects a point that is not in the list", () => {
    const fill = toAiFill(result({ delivery_point_id: "gone", affected_count: 7 }), ["p1"]);
    expect(fill.point).toBeUndefined();
    expect(fill.filled).toEqual(["affected"]);
    expect(fill.missing).toEqual(["điểm giao"]);
  });
});

describe("withoutAiMark", () => {
  it("drops only the edited field", () => {
    expect(withoutAiMark(["point", "day", "slot"], "day")).toEqual(["point", "slot"]);
    expect(withoutAiMark(["point"], "affected")).toEqual(["point"]);
  });
});
