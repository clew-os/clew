// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { Dish } from "@clew/api-client";

/**
 * An intermediate (bán thành phẩm, e.g. a broth) has no serving size: it is cooked and used by the
 * kilogram, never served. Master data marks it with `portion_size_g: 0`.
 */
export function isIntermediate(dish: Pick<Dish, "portion_size_g"> | undefined): boolean {
  return dish?.portion_size_g === 0;
}

/** Unit of a batch's planned/produced amount: kg for an intermediate, otherwise portions. */
export function batchUnit(dish: Pick<Dish, "portion_size_g"> | undefined): "kg" | "suất" {
  return isIntermediate(dish) ? "kg" : "suất";
}
