// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { Batch, Dish, Shipment } from "@clew/api-client";
import { describe, expect, it } from "vitest";
import { form3Failed, intermediateSources, portionsLeft, truckCanChange } from "./kitchen-batch-rules";

const batch = (over: Partial<Batch>) => ({ id: "b1", status: "finished", dish_id: "d1", portions_produced: 100, portions_planned: 90, ...over }) as Batch;
const dish = (id: string, size: number) => ({ id, portion_size_g: size }) as Dish;
const truck = (...items: [string, number][]) =>
  ({ items: items.map(([batch_id, portions]) => ({ batch_id, portions })) }) as unknown as Pick<Shipment, "items">;

describe("intermediateSources", () => {
  it("keeps only finished intermediates, never serving dishes or cancelled batches", () => {
    const dishes = [dish("rice", 200), dish("broth", 0)];
    const all = [
      batch({ id: "a", dish_id: "rice" }),
      batch({ id: "b", dish_id: "broth" }),
      batch({ id: "c", dish_id: "broth", status: "cooking" }),
      batch({ id: "d", dish_id: "broth", status: "discarded" }),
    ];
    expect(intermediateSources(all, dishes).map((b) => b.id)).toEqual(["b"]);
  });
});

describe("portionsLeft", () => {
  it("subtracts the portions on every truck, whatever its status", () => {
    expect(portionsLeft(batch({}), [truck(["b1", 30]), truck(["b1", 20], ["other", 99])])).toBe(50);
  });
  it("is the full batch when no truck has it, and never negative", () => {
    expect(portionsLeft(batch({}), [])).toBe(100);
    expect(portionsLeft(batch({}), [truck(["b1", 120])])).toBe(0);
  });
  it("falls back to the planned portions when none were recorded", () => {
    expect(portionsLeft(batch({ portions_produced: null }), [])).toBe(90);
  });
});

describe("truckCanChange", () => {
  it("is true only before the truck leaves and while it is not held", () => {
    expect(truckCanChange({ status: "planned" })).toBe(true);
    expect(truckCanChange({ status: "ready" })).toBe(true);
    for (const status of ["held", "dispatched", "delivered", "disposed"]) expect(truckCanChange({ status })).toBe(false);
  });
});

describe("form3Failed", () => {
  const shipment = { blockers: [{ rule: "P3", code: "P3_FORM3_FAILED", batch: "B-1" }, { rule: "P3", code: "P3_MISSING_FORM_3", batch: "B-2" }] };
  it("is true for the batch whose latest Mẫu 3 failed, not for one that is only missing", () => {
    expect(form3Failed(shipment, "B-1")).toBe(true);
    expect(form3Failed(shipment, "B-2")).toBe(false);
  });
});
