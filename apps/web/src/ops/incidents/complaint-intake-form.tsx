// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { DeliveryPoint, MealSlot } from "@clew/api-client";
import { useState } from "react";
import { useCreateComplaint } from "../../api/incident-mutations";
import { Badge, Button, Card, Field, inputClass } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { useBusinessClock } from "../../layout/business-clock";
import { type AiField, toAiFill, withoutAiMark } from "../../lib/complaint-ai-fill";
import { parseDecimal } from "../../lib/decimal";
import { MEAL_SLOTS, MEAL_SLOT_LABELS_VI } from "../../lib/labels-vi";
import { canDo } from "../../auth/roles";
import { currentSession } from "../../auth/keycloak-session";
import { ComplaintAiPaste } from "./complaint-ai-paste";

/** Intake of a complaint received by phone or at the CSKH desk (customers use the portal instead). */
export function ComplaintIntakeForm({ points }: { points: DeliveryPoint[] }) {
  const clock = useBusinessClock();
  const create = useCreateComplaint();
  const [pointId, setPointId] = useState("");
  const [channel, setChannel] = useState<"phone" | "cskh">("phone");
  const [day, setDay] = useState(clock.day());
  const [slot, setSlot] = useState<MealSlot>("lunch");
  const [affected, setAffected] = useState("");
  const [description, setDescription] = useState("");
  const [localError, setLocalError] = useState<string>();
  const [aiFilled, setAiFilled] = useState<AiField[]>([]);
  const [aiMissing, setAiMissing] = useState<string[]>([]);
  const mayUseAi = canDo(currentSession().roles, "complaintAiFill");
  const aiMark = (f: AiField) => (aiFilled.includes(f) ? <Badge tone="yellow">AI điền - kiểm tra lại</Badge> : undefined);
  const edited = (f: AiField) => setAiFilled((cur) => withoutAiMark(cur, f));

  function submit() {
    const count = affected.trim() === "" ? 0 : parseDecimal(affected);
    if (!pointId) return setLocalError("Chọn điểm giao bị ảnh hưởng.");
    if (count === undefined || !Number.isInteger(count) || count < 0) return setLocalError("Số người bị ảnh hưởng phải là số nguyên không âm.");
    setLocalError(undefined);
    create.mutate(
      { delivery_point_id: pointId, channel, service_date: day, meal_slot: slot, affected_count: count, description },
      { onSuccess: () => { setPointId(""); setAffected(""); setDescription(""); setAiFilled([]); setAiMissing([]); } },
    );
  }

  return (
    <Card title="Ghi nhận phản ánh mới">
      {mayUseAi && (
        <ComplaintAiPaste
          missing={aiMissing}
          onResult={(result, pasted) => {
            const fill = toAiFill(result, points.map((p) => p.id));
            if (fill.point !== undefined) setPointId(fill.point);
            if (fill.day !== undefined) setDay(fill.day);
            if (fill.slot) setSlot(fill.slot);
            if (fill.affected !== undefined) setAffected(fill.affected);
            setDescription(pasted); // the original text is the evidence, never an AI rewrite
            setAiFilled(fill.filled);
            setAiMissing(fill.missing);
          }}
        />
      )}
      <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
        <div className="md:col-span-2">
          <Field label="Điểm giao" hint={aiMark("point")}>
            <select className={inputClass} value={pointId} onChange={(e) => { setPointId(e.target.value); edited("point"); }}>
              <option value="">- Chọn điểm giao -</option>
              {points.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} - {p.customer_name}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <Field label="Kênh nhận">
          <select className={inputClass} value={channel} onChange={(e) => setChannel(e.target.value as "phone" | "cskh")}>
            <option value="phone">Điện thoại</option>
            <option value="cskh">CSKH trực tiếp</option>
          </select>
        </Field>
        <Field label="Số người bị ảnh hưởng" hint={aiMark("affected")}>
          <input className={inputClass} inputMode="numeric" value={affected} onChange={(e) => { setAffected(e.target.value); edited("affected"); }} placeholder="0" />
        </Field>
        <Field label="Ngày phục vụ" hint={aiMark("day")}>
          <input className={inputClass} type="date" value={day} onChange={(e) => { setDay(e.target.value); edited("day"); }} />
        </Field>
        <Field label="Bữa ăn" hint={aiMark("slot")}>
          <select className={inputClass} value={slot} onChange={(e) => { setSlot(e.target.value as MealSlot); edited("slot"); }}>
            {MEAL_SLOTS.map((s) => (
              <option key={s} value={s}>
                {MEAL_SLOT_LABELS_VI[s]}
              </option>
            ))}
          </select>
        </Field>
        <div className="md:col-span-2">
          <Field label="Mô tả (triệu chứng, món nghi ngờ)">
            <input className={inputClass} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={2000} />
          </Field>
        </div>
      </div>
      {localError && <p role="alert" className="mt-3 text-lg font-semibold text-red-800">{localError}</p>}
      <div className="mt-3 space-y-3">
        <Button busy={create.isPending} onClick={submit}>
          Ghi nhận phản ánh
        </Button>
        <ViolationBanner error={create.error} />
      </div>
    </Card>
  );
}
