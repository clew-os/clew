// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { Complaint, Incident } from "@clew/api-client";
import { useState } from "react";
import { useNavigate } from "react-router";
import { useAttachComplaints, useOpenIncident } from "../../api/incident-mutations";
import { Button } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";
import { incidentTitleForComplaint } from "../../lib/incident-title";

/** QA turns one open complaint into a new incident, or adds it to an incident that is not closed. */
export function ComplaintRowActions(props: { complaint: Complaint; pointName: string; openIncidents: Incident[] }) {
  const navigate = useNavigate();
  const open = useOpenIncident();
  const attach = useAttachComplaints();
  const [target, setTarget] = useState("");
  const chosen = target; // no default: attaching to the wrong incident cannot be undone

  return (
    <div className="flex flex-wrap items-end gap-3 pt-1">
      <Button
        variant="danger"
        busy={open.isPending}
        onClick={() =>
          open.mutate(
            { title: incidentTitleForComplaint(props.complaint.code, props.pointName), complaint_ids: [props.complaint.id] },
            { onSuccess: (incident) => navigate(`/ops/incidents/${incident.id}`) },
          )
        }
      >
        Mở sự cố
      </Button>
      {props.openIncidents.length > 0 && (
        <>
          <select
            aria-label="Sự cố để gắn phản ánh"
            className="min-h-12 rounded-lg border border-slate-400 bg-white px-3 text-lg"
            value={chosen}
            onChange={(e) => setTarget(e.target.value)}
          >
            <option value="">- Chọn sự cố -</option>
            {props.openIncidents.map((i) => (
              <option key={i.id} value={i.id}>
                {i.code} - {i.title}
              </option>
            ))}
          </select>
          <Button
            variant="secondary"
            busy={attach.isPending}
            disabled={!chosen}
            onClick={() => attach.mutate({ incidentId: chosen, complaintIds: [props.complaint.id] }, { onSuccess: () => navigate(`/ops/incidents/${chosen}`) })}
          >
            Gắn vào sự cố
          </Button>
        </>
      )}
      <div className="w-full">
        <ViolationBanner error={open.error ?? attach.error} />
      </div>
    </div>
  );
}
