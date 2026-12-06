// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { ClusterSuggestion, Complaint, SuspectRef } from "@clew/api-client";

export interface SuspectCandidate {
  type: SuspectRef["type"];
  id: string;
  label: string;
  locked: boolean;
}

const LOCKABLE = new Set<string>(["batch", "lot", "supplier"]);

export const candidateKey = (c: Pick<SuspectCandidate, "type" | "id">): string => `${c.type}:${c.id}`;

/** The batch complained about first, then everything upstream of it that can be locked. */
export function candidateNodes(suggestion: ClusterSuggestion): SuspectCandidate[] {
  const seen = new Set<string>([suggestion.batch_id]);
  const candidates: SuspectCandidate[] = [
    { type: "batch", id: suggestion.batch_id, label: `${suggestion.batch_code} · ${suggestion.dish}`, locked: false },
  ];
  for (const node of suggestion.upstream) {
    if (!LOCKABLE.has(node.type) || seen.has(node.id)) continue;
    seen.add(node.id);
    candidates.push({ type: node.type as SuspectRef["type"], id: node.id, label: node.label, locked: node.locked });
  }
  return candidates;
}

/**
 * Candidates of every suspect batch of an incident (already ordered by complaints/points), each batch
 * followed by what is upstream of it. A node shared by several batches (a supplier) is listed once.
 */
export function candidatesFromSuspects(suspects: readonly ClusterSuggestion[]): SuspectCandidate[] {
  const seen = new Set<string>();
  const all: SuspectCandidate[] = [];
  for (const suspect of suspects) {
    for (const candidate of candidateNodes(suspect)) {
      if (seen.has(candidateKey(candidate))) continue;
      seen.add(candidateKey(candidate));
      all.push(candidate);
    }
  }
  return all;
}

/** What QA ticked, in list order (the confirm step shows exactly these). */
export function pickedCandidates(candidates: readonly SuspectCandidate[], picked: ReadonlySet<string>): SuspectCandidate[] {
  return candidates.filter((c) => picked.has(candidateKey(c)));
}

/** Complaints of a suggestion that are not yet attached to an incident. */
export function openComplaintIds(suggestion: ClusterSuggestion, complaints: readonly Complaint[]): string[] {
  const open = new Set(complaints.filter((c) => c.status === "open").map((c) => c.id));
  return suggestion.complaint_ids.filter((id) => open.has(id));
}
