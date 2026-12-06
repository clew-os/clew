// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { useEffect, useState } from "react";
import {
  useApproveCustomerMessage,
  useCustomerMessage,
  useDraftCustomerMessage,
  useSaveCustomerMessage,
} from "../../api/ai-api";
import { currentSession } from "../../auth/keycloak-session";
import { canDo } from "../../auth/roles";
import { Badge, Button, Card } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { useBusinessClock } from "../../layout/business-clock";

/**
 * "Lời nhắn gửi khách hàng": QA drafts a short message (AI or fixed template), edits it and approves.
 * Only the approved text is shown to customers, on their recall/hold notice in the portal.
 */
export function CustomerMessageCard({ incidentId }: { incidentId: string }) {
  const clock = useBusinessClock();
  const allowed = canDo(currentSession().roles, "draftCustomerMessage");
  const message = useCustomerMessage(incidentId, allowed);
  const draft = useDraftCustomerMessage();
  const save = useSaveCustomerMessage();
  const approve = useApproveCustomerMessage();
  const [text, setText] = useState("");
  const [dirty, setDirty] = useState(false);
  const serverDraft = message.data?.draft ?? "";

  // A new draft from the server replaces the editor text unless QA is in the middle of editing.
  useEffect(() => {
    if (!dirty) setText(serverDraft);
  }, [serverDraft, dirty]);

  if (!allowed) return null;
  const data = message.data;
  const model = data?.draft_model;
  const badge =
    model === "qa" ? (
      <Badge tone="slate">QA đã sửa</Badge>
    ) : model && model !== "template" ? (
      <Badge tone="yellow">AI viết - QA phải đọc lại</Badge>
    ) : (
      <Badge tone="slate">Mẫu cố định (không dùng AI)</Badge>
    );
  const approvedIsCurrent = !!data?.approved && data.approved === data.draft && !dirty;

  return (
    <Card
      title="Lời nhắn gửi khách hàng"
      actions={data?.draft ? badge : undefined}
    >
      <p className="mb-3 text-base text-slate-700">
        Lời nhắn ngắn cho trường học, nhà máy về suất ăn bị giữ hoặc thu hồi. Khách chỉ thấy bản đã duyệt, trên thông báo của họ.
        Mọi khách có thông báo đều thấy cùng một lời nhắn, nên không ghi tên trường, nhà máy hay điểm giao. Khóa thêm nghi vấn
        thì lời nhắn đã duyệt được gỡ khỏi cổng khách hàng cho tới khi duyệt lại.
      </p>
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <Button
          variant="secondary"
          busy={draft.isPending}
          onClick={() => draft.mutate(incidentId, { onSuccess: () => setDirty(false) })}
        >
          {data?.draft ? "Soạn lại bằng AI" : "Soạn bằng AI"}
        </Button>
        {draft.isPending && <span role="status" className="text-lg text-slate-700">Đang soạn lời nhắn...</span>}
      </div>
      <textarea
        aria-label="Nội dung lời nhắn gửi khách hàng"
        className="min-h-40 w-full rounded-lg border border-slate-400 bg-white p-3 text-lg"
        value={text}
        maxLength={2000}
        placeholder="Chưa có lời nhắn. Bấm 'Soạn bằng AI' hoặc tự gõ."
        onChange={(e) => {
          setText(e.target.value);
          setDirty(true);
        }}
      />
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Button
          variant="secondary"
          busy={save.isPending}
          disabled={!dirty || draft.isPending || text.trim() === ""}
          onClick={() => save.mutate({ incidentId, text }, { onSuccess: () => setDirty(false) })}
        >
          Lưu chỉnh sửa
        </Button>
        <Button
          busy={approve.isPending}
          disabled={dirty || draft.isPending || !data?.draft || approvedIsCurrent}
          onClick={() => approve.mutate({ incidentId, text: data?.draft ?? "" })}
        >
          {data?.approved ? "Duyệt và gửi lại" : "Duyệt và gửi"}
        </Button>
        {dirty && <span className="text-base text-slate-700">Lưu chỉnh sửa trước khi duyệt.</span>}
      </div>
      {data?.approved && data.approved_at && (
        <p className="mt-3 rounded-lg bg-green-50 p-3 text-base text-green-900">
          <Badge tone="green">Khách đang thấy</Badge> Duyệt bởi {data.approved_by} lúc {clock.dateTime(data.approved_at)}.
          {!approvedIsCurrent && " Bản nháp hiện tại khác bản đã duyệt."}
        </p>
      )}
      <div className="mt-3 space-y-3">
        <ViolationBanner error={message.error ?? draft.error ?? save.error ?? approve.error} />
      </div>
    </Card>
  );
}
