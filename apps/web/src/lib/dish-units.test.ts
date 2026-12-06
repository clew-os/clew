// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { batchUnit, isIntermediate } from "./dish-units";

describe("dish units", () => {
  it("treats a dish without serving size as an intermediate measured in kg", () => {
    expect(isIntermediate({ portion_size_g: 0 })).toBe(true);
    expect(batchUnit({ portion_size_g: 0 })).toBe("kg");
  });

  it("counts served dishes in portions, and unknown dishes too", () => {
    expect(isIntermediate({ portion_size_g: 120 })).toBe(false);
    expect(batchUnit({ portion_size_g: 120 })).toBe("suất");
    expect(batchUnit(undefined)).toBe("suất");
  });
});
