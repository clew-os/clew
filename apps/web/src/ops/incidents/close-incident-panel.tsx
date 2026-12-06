// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { CloseRequest, IncidentDetail } from "@clew/api-client";
import { useState } from "react";
import { useApproveClose, useRejectClose, useRequestClose } from "../../api/incident-mutations";
import { canDo } from "../../auth/roles";
import { currentSession } from "../../auth/keycloak-session";
import { Badge, Button, Card, Field, inputClass } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { useBusinessClock } from "../../layout/business-clock";
import { CLOSE_REQUEST_STATUS_LABELS_VI } from "../../lib/labels-vi";

/** The approver decides on a pending request: approve, or reject with a note QA can read. */
function DecisionControls({ request }: { request: CloseRequest }) {
  const approve = useApproveClose();
  const reject = useRejectClose();
  const [note, setNote] = useState("");
  return (
    <div className="space-y-3">
      {/* Typing a rejection note means the approver is rejecting: approving now would be a misclick. */}
      <Button busy={approve.isPending} disabled={note.trim() !== ""} onClick={() => approve.mutate(request.id)}>
        Phê duyệt đóng sự cố
      </Button>
      <Field label="Lý do từ chối (bắt buộc nếu từ chối)">
        <input className={inputClass} value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} />
      </Field>
      <Button variant="danger" busy={reject.isPending} disabled={note.trim() === ""} onClick={() => reject.mutate({ requestId: request.id, note: note.trim() })}>
        Từ chối
      </Button>
      <ViolationBanner error={approve.error ?? reject.error} />
    </div>
  );
}

/** QA asks to close, but only once the incident report is approved (rule P5). */
function RequestControls({ incident }: { incident: IncidentDetail }) {
  const request = useRequestClose();
  const [note, setNote] = useState("");
  if (!incident.report_final) {
    return (
      <p role="status" className="rounded-lg bg-yellow-50 p-3 text-lg text-yellow-900">
        Cần phê duyệt báo cáo sự cố (thẻ "Báo cáo sự cố" ngay phía trên) trước khi đề nghị đóng. Soạn bản nháp, kiểm tra, phê duyệt báo cáo, rồi quay lại đây.
        Báo cáo đã duyệt sẽ mở lại để sửa khi khóa thêm nghi vấn, gắn thêm phản ánh, hoặc khi người duyệt từ chối đóng.
      </p>
    );
  }
  return (
    <div className="space-y-3">
      <Field label="Ghi chú đề nghị đóng (đã xử lý gì, vì sao an toàn)">
        <input className={inputClass} value={note} onChange={(e) => setNote(e.target.value)} maxLength={2000} />
      </Field>
      <Button variant="secondary" busy={request.isPending} onClick={() => request.mutate({ incidentId: incident.id, note }, { onSuccess: () => setNote("") })}>
        Đề nghị đóng sự cố
      </Button>
      <ViolationBanner error={request.error} />
    </div>
  );
}

/** Four-eyes close: QA requests, a different person with the approver role approves or rejects (rule P5). */
export function CloseIncidentPanel({ incident }: { incident: IncidentDetail }) {
  const clock = useBusinessClock();
  const roles = currentSession().roles;
  const pending = incident.close_requests.find((r) => r.status === "pending");
  const decided = incident.close_requests.filter((r) => r.status !== "pending");

  return (
    <Card title="Đóng sự cố (hai người xác nhận)">
      {incident.status === "closed" ? (
        <p className="text-lg">
          <Badge tone="green">Đã đóng</Badge> {incident.closed_at && <>lúc {clock.dateTime(incident.closed_at)}. </>}
          Các khóa đã được gỡ.
        </p>
      ) : pending ? (
        <div className="space-y-3">
          <p className="text-lg">
            <Badge tone="yellow">Chờ phê duyệt</Badge> Đề nghị đóng sự cố của <strong>{pending.requested_by}</strong> lúc{" "}
            {clock.dateTime(pending.requested_at)}.{pending.note && <> Ghi chú: {pending.note}</>}
          </p>
          {canDo(roles, "approveClose") ? (
            <DecisionControls request={pending} />
          ) : (
            <p className="text-base text-slate-700">Cần một người có vai trò người duyệt (khác người đề nghị) để phê duyệt hoặc từ chối.</p>
          )}
        </div>
      ) : canDo(roles, "requestClose") ? (
        <RequestControls incident={incident} />
      ) : (
        <p className="text-base text-slate-700">Chỉ QA được đề nghị đóng sự cố.</p>
      )}
      {decided.length > 0 && (
        <ul className="mt-3 space-y-1 text-base text-slate-700">
          {decided.map((r) => (
            <li key={r.id}>
              {CLOSE_REQUEST_STATUS_LABELS_VI[r.status] ?? r.status}: đề nghị bởi {r.requested_by}
              {r.decided_by && <>, quyết định bởi {r.decided_by}</>}
              {r.decision_note && <>. Lý do: {r.decision_note}</>}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
