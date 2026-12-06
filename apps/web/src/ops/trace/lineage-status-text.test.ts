// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { LineageNode } from "@clew/api-client";
import { describe, expect, it } from "vitest";
import { statusText } from "./lineage-table";

const node = (type: LineageNode["type"], status?: string): LineageNode =>
  ({ type, id: "x", label: "x", depth: 0, locked: false, status }) as LineageNode;

describe("statusText", () => {
  it("shows Vietnamese for lots, suppliers, batches and shipments", () => {
    expect(statusText(node("lot", "in_stock"))).toBe("Còn trong kho");
    expect(statusText(node("supplier", "active"))).toBe("Đang hoạt động");
    expect(statusText(node("batch", "finished"))).toBe("Hoàn tất");
    expect(statusText(node("shipment", "disposed"))).toBe("Đã hủy");
  });

  it("is empty without a status and keeps an unknown value visible", () => {
    expect(statusText(node("lot"))).toBe("");
    expect(statusText(node("lot", "brand_new"))).toBe("brand_new");
  });
});
