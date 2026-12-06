// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { useCallback, useState } from "react";
import { useApproveCustomerMessage, useCustomerMessages, useDraftCustomerMessage } from "../../api/ai-api";
import { currentSession } from "../../auth/keycloak-session";
import { canDo } from "../../auth/roles";
import { QueryBoundary } from "../../components/query-boundary";
import { Button, Card } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { canApprove, needsDraft } from "../../lib/customer-message-status";
import { CustomerMessageBlock } from "./customer-message-block";

/** Runs `run` over `items`, two at a time (the API lets two model calls run at once), one failure stops nothing. */
async function twoAtATime<T>(items: T[], run: (item: T) => Promise<unknown>, onError: (e: unknown) => void) {
  const queue = [...items];
  const worker = async () => {
    for (let item = queue.shift(); item !== undefined; item = queue.shift()) {
      await run(item).catch(onError);
    }
  };
  await Promise.all([worker(), worker()]);
}

/**
 * "Lời nhắn gửi từng khách hàng": one message per notified delivery point, written from that customer's own
 * notice. QA drafts (AI or fixed template), edits and approves; the customer sees only the approved text.
 */
export function CustomerMessageCard({ incidentId }: { incidentId: string }) {
  const allowed = canDo(currentSession().roles, "draftCustomerMessage");
  const messages = useCustomerMessages(incidentId, allowed);
  const draft = useDraftCustomerMessage();
  const approve = useApproveCustomerMessage();
  const [bulk, setBulk] = useState<{ what: string; done: number; total: number } | null>(null);
  const [bulkError, setBulkError] = useState<unknown>(null);
  const [dirty, setDirty] = useState<Record<string, boolean>>({});
  const onDirtyChange = useCallback((id: string, d: boolean) => setDirty((all) => (all[id] === d ? all : { ...all, [id]: d })), []);

  if (!allowed) return null;
  const list = messages.data ?? [];
  const toDraft = list.filter(needsDraft);
  const toApprove = list.filter(canApprove);
  const anyDirty = Object.values(dirty).some(Boolean);

  async function runAll(what: string, items: typeof list, run: (m: (typeof list)[number]) => Promise<unknown>) {
    setBulkError(null);
    setBulk({ what, done: 0, total: items.length });
    const step = (m: (typeof list)[number]) => run(m).finally(() => setBulk((b) => b && { ...b, done: b.done + 1 }));
    await twoAtATime(items, step, (e) => setBulkError((prev: unknown) => prev ?? e));
    setBulk(null);
  }

  return (
    <Card title="Lời nhắn gửi từng khách hàng">
      <p className="mb-3 text-base text-slate-700">
        Mỗi trường, nhà máy có thông báo nhận một lời nhắn riêng, viết từ chính thông báo của họ: bữa nào, món gì, bao
        nhiêu suất, đã giao (bếp thu hồi) hay đang giữ tại bếp, và họ cần làm gì. Khách chỉ thấy bản đã duyệt, ngay dưới
        thông báo của mình. Khóa thêm nghi vấn làm thông báo đổi thì lời nhắn cũ tự gỡ khỏi cổng khách hàng cho tới khi
        soạn và duyệt lại.
      </p>
      <QueryBoundary query={messages}>
        {(items) =>
          items.length === 0 ? (
            <p className="text-lg text-slate-600">Chưa có thông báo nào. Thông báo có sau khi khóa nghi vấn vài giây.</p>
          ) : (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-3">
                <Button
                  variant="secondary"
                  busy={bulk?.what === "draft"}
                  disabled={!!bulk || anyDirty || toDraft.length === 0}
                  onClick={() => runAll("draft", toDraft, (m) => draft.mutateAsync({ incidentId, noticeId: m.notice_id }))}
                >
                  Soạn cho tất cả ({toDraft.length})
                </Button>
                <Button
                  busy={bulk?.what === "approve"}
                  disabled={!!bulk || anyDirty || toApprove.length === 0}
                  onClick={() =>
                    runAll("approve", toApprove, (m) => approve.mutateAsync({ incidentId, noticeId: m.notice_id, text: m.draft ?? "" }))
                  }
                >
                  Duyệt tất cả bản đã soạn ({toApprove.length})
                </Button>
                {bulk && (
                  <span role="status" className="text-lg text-slate-700">
                    {bulk.what === "draft" ? "Đang soạn" : "Đang duyệt"} {bulk.done}/{bulk.total}...
                  </span>
                )}
                {anyDirty && !bulk && <span className="text-base text-slate-700">Lưu các chỉnh sửa trước khi làm cho tất cả.</span>}
              </div>
              <ViolationBanner error={bulkError} />
              {items.map((m) => (
                <CustomerMessageBlock key={m.notice_id} incidentId={incidentId} message={m} busyAll={!!bulk} onDirtyChange={onDirtyChange} />
              ))}
            </div>
          )
        }
      </QueryBoundary>
    </Card>
  );
}
