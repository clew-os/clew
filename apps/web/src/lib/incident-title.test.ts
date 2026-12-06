// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { incidentTitleForComplaint } from "./incident-title";

describe("incidentTitleForComplaint", () => {
  it("names the complaint and the delivery point", () => {
    expect(incidentTitleForComplaint("PA-261206-004-A1B", "Trường Mầm non C")).toBe("Phản ánh PA-261206-004-A1B - Trường Mầm non C");
  });
});
