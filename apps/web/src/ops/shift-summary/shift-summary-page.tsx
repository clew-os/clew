// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { useState } from "react";
import { useDraftShiftSummary, useShiftSummary } from "../../api/ai-api";
import { currentSession } from "../../auth/keycloak-session";
import { canDo } from "../../auth/roles";
import { QueryBoundary } from "../../components/query-boundary";
import { Badge, Button, Card, Field, PageTitle, RoleNotice, inputClass } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { useBusinessClock } from "../../layout/business-clock";
import { blockRows, draftBadge, summaryRows } from "../../lib/shift-summary-rows";

/** "Tóm tắt ca" for the director: the numbers of one service day from the database, plus an optional AI paragraph. */
export function ShiftSummaryPage() {
  const clock = useBusinessClock();
  const allowed = canDo(currentSession().roles, "viewShiftSummary");
  const [day, setDay] = useState(clock.day());
  const summary = useShiftSummary(day);
  const draft = useDraftShiftSummary();

  if (!allowed) return <RoleNotice>Màn hình này dành cho giám đốc, QA và người duyệt.</RoleNotice>;
  const badge = draft.data ? draftBadge(draft.data.ai_used) : undefined;

  return (
    <>
      <PageTitle hint="Số liệu của một ngày làm việc, tính từ dữ liệu của hệ thống.">Tóm tắt ca</PageTitle>
      <div className="mb-4 max-w-xs">
        <Field label="Ngày">
          <input
            className={inputClass}
            type="date"
            value={day}
            max={clock.day()}
            onChange={(e) => {
              if (!e.target.value) return;
              setDay(e.target.value);
              draft.reset(); // a paragraph belongs to the day it was written for
            }}
          />
        </Field>
      </div>
      <div className="space-y-4">
        <QueryBoundary query={summary}>
          {(s) => (
            <Card title={`Số liệu ngày ${s.date}`}>
              <table className="w-full text-lg">
                <tbody>
                  {summaryRows(s).map((r) => (
                    <tr key={r.label} className={`border-t border-slate-200 ${r.attention ? "bg-yellow-50" : ""}`}>
                      <th scope="row" className="py-2 pr-3 text-left font-semibold text-slate-700">{r.area}</th>
                      <td className="py-2 pr-3">{r.label}</td>
                      <td className="py-2 text-right font-mono text-xl font-bold">{r.value}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <h3 className="mt-4 text-lg font-bold">Hệ thống chặn thao tác sai ({s.blocks_total})</h3>
              {s.blocks.length === 0 ? (
                <p className="text-lg text-slate-600">Không có lần chặn nào.</p>
              ) : (
                <ul className="divide-y divide-slate-200 text-lg">
                  {blockRows(s).map((b) => (
                    <li key={b.label} className="flex justify-between gap-3 py-2">
                      <span>{b.label}</span>
                      <span className="font-mono font-bold">{b.count}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          )}
        </QueryBoundary>
        <Card title="Tóm tắt bằng lời" actions={badge && <Badge tone={badge.tone}>{badge.text}</Badge>}>
          <Button variant="secondary" busy={draft.isPending} onClick={() => draft.mutate(day)}>
            AI viết tóm tắt
          </Button>
          {draft.data && <p className="mt-3 whitespace-pre-line text-lg">{draft.data.text}</p>}
          <p className="mt-3 text-base text-slate-600">Đoạn văn không được lưu. Khi cần số chính xác, xem bảng ở trên.</p>
          <div className="mt-3 space-y-3">
            <ViolationBanner error={draft.error} />
          </div>
        </Card>
      </div>
    </>
  );
}
