// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { Batch, Dish, Shipment } from "@clew/api-client";
import { isIntermediate } from "./dish-units";

/** Finished intermediates (broth etc., in kg) of the day: the only batches that can go into another batch. */
export function intermediateSources(batches: Batch[], dishes: Dish[]): Batch[] {
  return batches.filter((b) => b.status === "finished" && isIntermediate(dishes.find((d) => d.id === b.dish_id)));
}

/**
 * Portions of a batch not yet on any truck. Every truck counts, whatever its status: held, disposed or
 * dispatched food has left the batch; a batch taken off a truck frees its portions. Mirrors the server rule.
 */
export function portionsLeft(batch: Pick<Batch, "id" | "portions_produced" | "portions_planned">, shipments: Pick<Shipment, "items">[]): number {
  const made = batch.portions_produced || batch.portions_planned;
  const onTrucks = shipments
    .flatMap((s) => s.items)
    .filter((i) => i.batch_id === batch.id)
    .reduce((sum, i) => sum + i.portions, 0);
  return Math.max(made - onTrucks, 0);
}

/** A truck that has not left and is not held: the only state in which its load can change. */
export function truckCanChange(shipment: Pick<Shipment, "status">): boolean {
  return shipment.status === "planned" || shipment.status === "ready";
}

/** The latest Mẫu 3 of this batch on this truck was recorded but not passed (the server says so in the blockers). */
export function form3Failed(shipment: Pick<Shipment, "blockers">, batchCode: string): boolean {
  return shipment.blockers.some((b) => b.code === "P3_FORM3_FAILED" && b.batch === batchCode);
}
