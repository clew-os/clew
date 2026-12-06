// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0

const FORMATTERS = new Map<number, Intl.NumberFormat>();

function formatterFor(maxDecimals: number): Intl.NumberFormat {
  let f = FORMATTERS.get(maxDecimals);
  if (!f) {
    // No thousands separator: amounts here are small, and in Vietnamese "10.400" reads as ten thousand four hundred.
    f = new Intl.NumberFormat("vi-VN", { useGrouping: false, maximumFractionDigits: maxDecimals });
    FORMATTERS.set(maxDecimals, f);
  }
  return f;
}

/**
 * The one way kitchen screens show amounts (kg, °C, g, ml): comma decimal, no trailing zeros,
 * at most `maxDecimals` (default 3) decimals. The API sends decimals as strings ("10.400", "82.0"),
 * which a Vietnamese reader takes as thousands. A value that is not a number is returned as it came.
 */
export function formatNumberVi(value: string | number, maxDecimals = 3): string {
  const n = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(n) || String(value).trim() === "") return String(value);
  return formatterFor(maxDecimals).format(n + 0); // "+ 0" turns -0 into 0
}
