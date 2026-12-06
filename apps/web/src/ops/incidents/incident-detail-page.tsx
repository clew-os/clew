// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { useState } from "react";
import { Link, useParams } from "react-router";
import { useIncident, useIncidentSuspects } from "../../api/incident-queries";
import { canDo } from "../../auth/roles";
import { currentSession } from "../../auth/keycloak-session";
import { QueryBoundary } from "../../components/query-boundary";
import { Badge, Card, PageTitle } from "../../components/ui-primitives";
import { useBusinessClock } from "../../layout/business-clock";
import { INCIDENT_STATUS_LABELS_VI } from "../../lib/labels-vi";
import { candidatesFromSuspects } from "../../lib/suspect-candidates";
import { AffectedShipmentsCard } from "./affected-shipments-card";
import { CloseIncidentPanel } from "./close-incident-panel";
import { IncidentComplaintsCard } from "./incident-complaints-card";
import { CustomerMessageCard } from "./customer-message-card";
import { EscalatedBadge } from "./incident-card";
import { IncidentReportPanel } from "./incident-report-panel";
import { SuspectConfirmPanel } from "./suspect-confirm-panel";

const traceLink = "flex min-h-11 items-center rounded-lg border border-slate-400 bg-white px-4 text-base font-semibold hover:bg-slate-50";

export function IncidentDetailPage() {
  const { id = "" } = useParams();
  const clock = useBusinessClock();
  const [pollMs, setPollMs] = useState<number>();
  const incident = useIncident(id, pollMs);
  const roles = currentSession().roles;
  const mayConfirm = canDo(roles, "confirmSuspects");
  // The server answers QA and approver; the batches come from this incident's own complaints.
  const suspects = useIncidentSuspects(id, mayConfirm || canDo(roles, "approveClose"));

  return (
    <QueryBoundary query={incident}>
      {(inc) => (
        <>
          <Link to="/ops/incidents" className="mb-2 inline-flex min-h-11 items-center text-lg font-semibold text-blue-800 underline">
            Tất cả sự cố
          </Link>
          <PageTitle hint={`Mở bởi ${inc.opened_by} lúc ${clock.dateTime(inc.opened_at)}`}>
            <span className="font-mono">{inc.code}</span> - {inc.title}
          </PageTitle>
          <div className="mb-4 flex flex-wrap items-center gap-2">
            <Badge tone={inc.status === "closed" ? "slate" : inc.status === "contained" ? "yellow" : "red"}>
              {INCIDENT_STATUS_LABELS_VI[inc.status] ?? inc.status}
            </Badge>
            {inc.escalated && <EscalatedBadge />}
            {(suspects.data ?? []).map((s) => (
              <Link key={s.batch_id} to={`/ops/trace?type=batch&ref=${encodeURIComponent(s.batch_code)}&direction=both`} className={traceLink}>
                Xem truy vết mẻ {s.batch_code}
              </Link>
            ))}
          </div>
          <div className="space-y-4">
            <IncidentComplaintsCard incident={inc} />
            {mayConfirm && (
              <SuspectConfirmPanel
                incidentId={inc.id}
                candidates={candidatesFromSuspects(suspects.data ?? [])}
                closed={inc.status === "closed"}
                loading={suspects.isPending}
              />
            )}
            {inc.locks.length > 0 && (
              <Card title={`Khóa đang hiệu lực (${inc.locks.filter((l) => l.active).length}/${inc.locks.length})`}>
                <ul className="space-y-1 text-lg">
                  {inc.locks.map((l) => (
                    <li key={l.id} className="flex flex-wrap items-center gap-2">
                      <Badge tone={l.active ? "red" : "slate"}>{l.active ? "Đang khóa" : "Đã gỡ"}</Badge>
                      <Link to={`/ops/trace?type=${l.target_type}&ref=${l.target_id}&direction=both`} className="font-mono underline">
                        {l.target_type}:{l.target_id.slice(0, 8)}
                      </Link>
                      <span className="text-base text-slate-600">bởi {l.created_by} lúc {clock.dateTime(l.created_at)}</span>
                    </li>
                  ))}
                </ul>
              </Card>
            )}
            <AffectedShipmentsCard incident={inc} />
            <IncidentReportPanel incident={inc} onPoll={setPollMs} />
            <CustomerMessageCard incidentId={inc.id} />
            <CloseIncidentPanel incident={inc} />
          </div>
        </>
      )}
    </QueryBoundary>
  );
}
