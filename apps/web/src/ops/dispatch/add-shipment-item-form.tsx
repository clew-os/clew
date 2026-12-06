// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { Batch, Dish } from "@clew/api-client";
import { useState } from "react";
import { useAddShipmentItem } from "../../api/mutations";
import { Button, Field, inputClass } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { parsePositiveInt } from "../../lib/decimal";

/** Put a finished batch on the truck (chef only). */
export function AddShipmentItemForm(props: {
  shipmentId: string;
  batches: Batch[];
  dishes: Dish[];
  /** Portions of a batch not yet on any truck. */
  leftOf: (batchId: string) => number;
}) {
  const add = useAddShipmentItem();
  const [batchId, setBatchId] = useState("");
  const [portions, setPortions] = useState("");
  const [localError, setLocalError] = useState<string>();

  function choose(id: string) {
    setBatchId(id);
    const left = id ? props.leftOf(id) : 0;
    if (left > 0) setPortions(String(left)); // what is left, not the whole batch
  }

  function submit() {
    const amount = parsePositiveInt(portions);
    if (!batchId) return setLocalError("Chọn mẻ đưa lên xe.");
    if (amount === undefined) return setLocalError("Nhập số suất (số nguyên lớn hơn 0).");
    if (amount > props.leftOf(batchId)) return setLocalError(`Mẻ này chỉ còn ${props.leftOf(batchId)} suất chưa lên xe.`);
    setLocalError(undefined);
    add.mutate(
      { shipmentId: props.shipmentId, body: { batch_id: batchId, portions: amount } },
      { onSuccess: () => { setBatchId(""); setPortions(""); } },
    );
  }

  return (
    <div className="space-y-3 rounded-xl bg-slate-50 p-3">
      <div className="flex flex-wrap items-end gap-3">
        <div className="min-w-64 flex-1">
          <Field label="Thêm mẻ lên xe">
            <select className={inputClass} value={batchId} onChange={(e) => choose(e.target.value)}>
              <option value="">- Chọn mẻ đã xong -</option>
              {props.batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.batch_code} - {props.dishes.find((d) => d.id === b.dish_id)?.name ?? "Món"} (còn {props.leftOf(b.id)} suất)
                </option>
              ))}
            </select>
          </Field>
        </div>
        <div className="w-40">
          <Field label="Số suất">
            <input className={inputClass} inputMode="numeric" value={portions} onChange={(e) => setPortions(e.target.value)} />
          </Field>
        </div>
        <Button busy={add.isPending} onClick={submit}>
          Thêm
        </Button>
      </div>
      {localError && <p role="alert" className="text-lg font-semibold text-red-800">{localError}</p>}
      <ViolationBanner error={add.error} />
    </div>
  );
}
