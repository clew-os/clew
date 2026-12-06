// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { CustomerMessage } from "@clew/api-client";
import { useEffect, useState } from "react";
import { useApproveCustomerMessage, useDraftCustomerMessage, useSaveCustomerMessage } from "../../api/ai-api";
import { Badge, Button } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { useBusinessClock } from "../../layout/business-clock";
import { canApprove, mealLine, messageStatus } from "../../lib/customer-message-status";

interface Props {
  incidentId: string;
  message: CustomerMessage;
  /** A bulk draft or approval is running in the card: single actions wait for it. */
  busyAll: boolean;
  onDirtyChange: (noticeId: string, dirty: boolean) => void;
}

/** One customer's message: what its notice says, the editable draft, and approval. */
export function CustomerMessageBlock({ incidentId, message: m, busyAll, onDirtyChange }: Props) {
  const clock = useBusinessClock();
  const draft = useDraftCustomerMessage();
  const save = useSaveCustomerMessage();
  const approve = useApproveCustomerMessage();
  const [text, setText] = useState("");
  const [dirty, setDirty] = useState(false);
  // The notice as QA saw it when the edit began: saving refuses (409) if the notice changed since.
  const [editBasis, setEditBasis] = useState(m.content_basis);
  const ref = { incidentId, noticeId: m.notice_id };
  const busy = busyAll || draft.isPending || save.isPending || approve.isPending;
  const status = messageStatus(m);

  // A new draft from the server replaces the editor text unless QA is in the middle of editing.
  useEffect(() => {
    if (!dirty) setText(m.draft ?? "");
  }, [m.draft, dirty]);
  useEffect(() => onDirtyChange(m.notice_id, dirty), [m.notice_id, dirty, onDirtyChange]);
  useEffect(() => () => onDirtyChange(m.notice_id, false), [m.notice_id, onDirtyChange]);

  return (
    <section aria-label={`Lời nhắn cho ${m.delivery_point}`} className="rounded-lg p-3 ring-1 ring-slate-300">
      <header className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-lg font-bold">
          {m.delivery_point} <span className="font-normal text-slate-700">({m.customer})</span>
        </h3>
        <Badge tone={status.tone}>{status.text}</Badge>
      </header>
      <ul className="mb-2 text-base text-slate-700">
        {m.meals.map((meal) => (
          <li key={`${meal.date}-${meal.meal}-${meal.action}`}>{mealLine(meal)}</li>
        ))}
      </ul>
      <textarea
        aria-label={`Nội dung lời nhắn cho ${m.delivery_point}`}
        className="min-h-36 w-full rounded-lg border border-slate-400 bg-white p-3 text-lg"
        value={text}
        maxLength={2000}
        placeholder="Chưa có lời nhắn. Bấm 'Soạn bằng AI' hoặc tự gõ."
        onChange={(e) => {
          if (!dirty) setEditBasis(m.content_basis);
          setText(e.target.value);
          setDirty(true);
        }}
      />
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <Button variant="secondary" busy={draft.isPending} disabled={busy} onClick={() => draft.mutate(ref, { onSuccess: () => setDirty(false) })}>
          {m.draft ? "Soạn lại bằng AI" : "Soạn bằng AI"}
        </Button>
        <Button
          variant="secondary"
          busy={save.isPending}
          disabled={!dirty || busy || text.trim() === ""}
          onClick={() => save.mutate({ ...ref, text, contentBasis: editBasis }, { onSuccess: () => setDirty(false) })}
        >
          Lưu chỉnh sửa
        </Button>
        <Button busy={approve.isPending} disabled={dirty || busy || !canApprove(m)} onClick={() => approve.mutate({ ...ref, text: m.draft ?? "" })}>
          {m.approved ? "Duyệt và gửi lại" : "Duyệt và gửi"}
        </Button>
        {draft.isPending && <span role="status" className="text-lg text-slate-700">Đang soạn lời nhắn...</span>}
        {dirty && <span className="text-base text-slate-700">Lưu chỉnh sửa trước khi duyệt.</span>}
      </div>
      {m.approved && m.approved_at && (
        <p className="mt-2 text-base text-slate-700">
          Bản đã duyệt: {m.approved_by} lúc {clock.dateTime(m.approved_at)}.
          {m.approved_shown && m.approved !== m.draft && " Bản nháp hiện tại khác bản khách đang thấy."}
        </p>
      )}
      <div className="mt-2 space-y-2">
        <ViolationBanner error={draft.error ?? save.error ?? approve.error} />
      </div>
    </section>
  );
}
