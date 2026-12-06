// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { type Ingredient, type ReceivingOut, formatNumberVi, toFindings } from "@clew/api-client";
import { Button } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { useBusinessClock } from "../../layout/business-clock";

/**
 * Shown in place of the form after a successful receiving: new lots, plus any warnings (yellow).
 * "Nhận lô hàng khác" brings back the form, already emptied.
 */
export function ReceivingResult(props: { result: ReceivingOut; ingredients: Ingredient[]; onClose: () => void }) {
  const { result, ingredients } = props;
  const clock = useBusinessClock();
  return (
    <div className="space-y-3">
      <div role="status" className="rounded-xl border-2 border-green-600 bg-green-50 p-4 text-green-900">
        <h2 className="text-xl font-bold">
          Đã nhận hàng {result.code} lúc {clock.time(result.received_at)}
        </h2>
        <ul className="mt-2 space-y-1 text-lg">
          {result.lots.map((lot) => (
            <li key={lot.id}>
              Lô <span className="font-mono font-bold">{lot.lot_code}</span> -{" "}
              {ingredients.find((i) => i.id === lot.ingredient_id)?.name ?? "Nguyên liệu"}: {formatNumberVi(lot.qty_kg)} kg
              {lot.temp_c !== null && `, ${formatNumberVi(lot.temp_c)} °C`}
            </li>
          ))}
        </ul>
      </div>
      <ViolationBanner warnings={toFindings(result.warnings)} />
      <Button className="w-full md:w-auto" onClick={props.onClose}>
        Nhận lô hàng khác
      </Button>
    </div>
  );
}
