// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { formatNumberVi } from "./number-format-vi";

describe("formatNumberVi", () => {
  it("drops trailing zeros and uses a comma", () => {
    expect(formatNumberVi("10.400")).toBe("10,4");
    expect(formatNumberVi("101.400")).toBe("101,4");
    expect(formatNumberVi("82.0")).toBe("82");
    expect(formatNumberVi("-19.0")).toBe("-19");
    expect(formatNumberVi(3.5)).toBe("3,5");
  });
  it("shows up to three decimals and never a thousands separator", () => {
    expect(formatNumberVi("0.1256")).toBe("0,126");
    expect(formatNumberVi("20000")).toBe("20000");
    expect(formatNumberVi(1234567.5)).toBe("1234567,5");
  });
  it("honours a smaller decimal limit", () => {
    expect(formatNumberVi("82.46", 1)).toBe("82,5");
  });
  it("shows zero plainly and leaves non-numbers alone", () => {
    expect(formatNumberVi("-0.000")).toBe("0");
    expect(formatNumberVi("abc")).toBe("abc");
    expect(formatNumberVi("")).toBe("");
  });
});
