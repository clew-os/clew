// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { IncidentDetail } from "@clew/api-client";
import { ComplaintPhotos } from "../../components/complaint-photos";
import { SlaCountdown } from "../../components/sla-countdown";
import { Card } from "../../components/ui-primitives";
import { useBusinessClock } from "../../layout/business-clock";
import { formatServiceDate } from "../../lib/format-date-vi";
import { mealSlotLabel } from "../../lib/labels-vi";

/** Complaints attached to the incident, with the photos the customers sent. */
export function IncidentComplaintsCard({ incident }: { incident: IncidentDetail }) {
  const clock = useBusinessClock();
  return (
    <Card title={`Phản ánh liên quan (${incident.complaints.length})`}>
      <ul className="divide-y divide-slate-200">
        {incident.complaints.map((c) => (
          <li key={c.id} className="space-y-1 py-2">
            <p className="text-lg">
              <span className="font-mono font-semibold">{c.code}</span> - {formatServiceDate(c.service_date)}, {mealSlotLabel(c.meal_slot).toLowerCase()}, {c.affected_count} người
            </p>
            {c.description && <p className="text-base text-slate-700">{c.description}</p>}
            <ComplaintPhotos area="ops" fileIds={c.file_ids ?? []} />
            <SlaCountdown complaint={c} offsetMs={clock.offsetMs} />
          </li>
        ))}
        {incident.complaints.length === 0 && <li className="py-2 text-lg text-slate-600">Sự cố chưa gắn phản ánh nào.</li>}
      </ul>
    </Card>
  );
}
