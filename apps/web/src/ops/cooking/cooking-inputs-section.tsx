// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { type Batch, formatNumberVi } from "@clew/api-client";
import { useState } from "react";
import { useCancelBatch, useRemoveBatchInput } from "../../api/mutations";
import { useBatchInputs } from "../../api/read-queries";
import { Button } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";

/**
 * What is already in a batch that is still cooking, with "Gỡ" on each line (a wrong lot or a typo is taken
 * back, audited, and its kilograms are free again). A batch with no lines left can be cancelled: it was
 * started by mistake. After "Hoàn tất" nothing here can be undone (Mẫu 2 is the record).
 */
export function CookingInputsSection({ batch }: { batch: Batch }) {
  const inputs = useBatchInputs(batch.id);
  const remove = useRemoveBatchInput();
  const cancel = useCancelBatch();
  const [confirming, setConfirming] = useState(false);
  const lines = inputs.data ?? [];

  return (
    <div className="space-y-3">
      {lines.length > 0 && (
        <div role="status">
          <p className="text-base font-semibold text-slate-700">Đã ghi trong mẻ này:</p>
          <ul className="space-y-1 text-lg text-green-900">
            {lines.map((i) => (
              <li key={i.id} className="flex flex-wrap items-center gap-3">
                <span>
                  {i.label}: {formatNumberVi(i.qty_kg)} kg <span className="text-base text-slate-600">({i.added_by})</span>
                </span>
                <Button
                  variant="secondary"
                  busy={remove.isPending && remove.variables?.inputId === i.id}
                  onClick={() => remove.mutate({ batchId: batch.id, inputId: i.id })}
                >
                  Gỡ
                </Button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <ViolationBanner error={remove.error} title="Không gỡ được nguyên liệu" />
      {inputs.data && lines.length === 0 && (
        <div className="flex flex-wrap items-center gap-3">
          {confirming ? (
            <>
              <span className="text-lg font-semibold">Hủy mẻ {batch.batch_code}?</span>
              <Button variant="danger" busy={cancel.isPending} onClick={() => cancel.mutate(batch.id, { onSettled: () => setConfirming(false) })}>
                Xác nhận hủy mẻ
              </Button>
              <Button variant="secondary" onClick={() => setConfirming(false)}>
                Không
              </Button>
            </>
          ) : (
            <Button variant="secondary" onClick={() => setConfirming(true)}>
              Hủy mẻ (bắt đầu nhầm)
            </Button>
          )}
        </div>
      )}
      <ViolationBanner error={cancel.error} title="Không hủy được mẻ" />
    </div>
  );
}
