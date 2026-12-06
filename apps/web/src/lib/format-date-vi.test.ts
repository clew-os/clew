// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { formatServiceDate } from "./format-date-vi";

describe("formatServiceDate", () => {
  it("writes the day first", () => {
    expect(formatServiceDate("2026-12-05")).toBe("05/12/2026");
    expect(formatServiceDate("2026-01-09T10:00:00Z")).toBe("09/01/2026");
  });

  it("leaves other text alone", () => {
    expect(formatServiceDate("hôm qua")).toBe("hôm qua");
  });
});
