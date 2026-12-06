// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { useState } from "react";
import { Link } from "react-router";
import { useOpenItems, useShiftSummary } from "../../api/ai-api";
import { currentSession } from "../../auth/keycloak-session";
import { canDo } from "../../auth/roles";
import { QueryBoundary } from "../../components/query-boundary";
import { Card, Field, PageTitle, RoleNotice, inputClass } from "../../components/ui-primitives";
import { useBusinessClock } from "../../layout/business-clock";
import { formatServiceDate } from "../../lib/format-date-vi";
import { blockRows, openItemSections, summaryRows } from "../../lib/shift-summary-rows";

/** "Tóm tắt ca" for the director: the numbers of one service day from the database, plus what is still open right now. */
export function ShiftSummaryPage() {
  const clock = useBusinessClock();
  const allowed = canDo(currentSession().roles, "viewShiftSummary");
  const [day, setDay] = useState(clock.day());
  const summary = useShiftSummary(day);

  if (!allowed) return <RoleNotice>Màn hình này dành cho giám đốc, QA và người duyệt.</RoleNotice>;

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
            }}
          />
        </Field>
      </div>
      <div className="space-y-4">
        <QueryBoundary query={summary}>
          {(s) => (
            <Card title={`Số liệu ngày ${formatServiceDate(s.date)}`}>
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
        <OpenItemsCard />
      </div>
    </>
  );
}

/** Current state, not the chosen day: each list is oldest first and computed by the server without AI. */
function OpenItemsCard() {
  const clock = useBusinessClock();
  const open = useOpenItems();
  return (
    <Card title="Việc còn mở (lúc này)">
      <p className="mb-3 text-base text-slate-600">Tình trạng hiện tại, không phụ thuộc ngày đang chọn. Mục cũ nhất ở trên cùng.</p>
      <QueryBoundary query={open}>
        {(items) => {
          const sections = openItemSections(items, clock.dateTime);
          if (sections.every((s) => s.total === 0)) return <p className="text-lg text-slate-600">Không còn việc nào mở.</p>;
          return (
            <div className="space-y-4">
              {sections.map((s) => (
                <section key={s.title}>
                  <h3 className="text-lg font-bold">
                    {s.title} ({s.total})
                  </h3>
                  {s.rows.length === 0 ? (
                    <p className="text-lg text-slate-600">Không có.</p>
                  ) : (
                    <ul className="divide-y divide-slate-200 text-lg">
                      {s.rows.map((r) => (
                        <li key={r.key} className={`py-2 ${r.late ? "font-semibold text-red-700" : ""}`}>
                          {r.href ? (
                            <Link to={r.href} className="font-semibold text-blue-800 underline">
                              {r.text}
                            </Link>
                          ) : (
                            r.text
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                  {s.more && <p className="text-base text-slate-600">{s.more}</p>}
                </section>
              ))}
            </div>
          );
        }}
      </QueryBoundary>
    </Card>
  );
}
