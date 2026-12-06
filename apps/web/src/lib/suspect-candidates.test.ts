// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { ClusterSuggestion, Complaint, LineageNode } from "@clew/api-client";
import { describe, expect, it } from "vitest";
import { candidateKey, candidateNodes, candidatesFromSuspects, openComplaintIds, pickedCandidates } from "./suspect-candidates";

const node = (type: LineageNode["type"], id: string, label: string, locked = false): LineageNode => ({
  type,
  id,
  label,
  depth: 1,
  locked,
});

const suggestion = (batch: string, complaintIds: string[], upstream: LineageNode[] = []): ClusterSuggestion => ({
  batch_id: batch,
  batch_code: `B-${batch}`,
  dish: "Canh rau cải",
  n_complaints: complaintIds.length,
  n_points: 2,
  complaint_ids: complaintIds,
  upstream,
});

describe("candidateNodes", () => {
  it("lists the batch first, then lockable upstream nodes without duplicates", () => {
    const s = suggestion("b1", ["c1"], [
      node("lot", "l1", "LOT-1 · Rau cải", true),
      node("supplier", "s1", "NCC-02 · Rau an toàn"),
      node("batch", "b1", "same as the suggestion's batch"),
      node("asset", "a1", "Tủ mát"),
      node("lot", "l1", "duplicate"),
    ]);
    expect(candidateNodes(s).map(candidateKey)).toEqual(["batch:b1", "lot:l1", "supplier:s1"]);
    expect(candidateNodes(s)[1]?.locked).toBe(true);
  });
});

describe("candidatesFromSuspects", () => {
  it("offers every suspect batch, not only the first, and lists a shared supplier once", () => {
    const shared = node("supplier", "s1", "NCC-02");
    const a = suggestion("a", ["c1"], [node("lot", "l1", "LOT-A"), shared]);
    const b = suggestion("b", ["c2"], [node("lot", "l2", "LOT-B"), shared]);
    expect(candidatesFromSuspects([a, b]).map(candidateKey)).toEqual(["batch:a", "lot:l1", "supplier:s1", "batch:b", "lot:l2"]);
  });

  it("is empty when the incident has no suspects", () => {
    expect(candidatesFromSuspects([])).toEqual([]);
  });
});

describe("pickedCandidates", () => {
  it("keeps what was ticked in list order", () => {
    const all = candidateNodes(suggestion("b1", [], [node("lot", "l1", "LOT-1")]));
    expect(pickedCandidates(all, new Set(["lot:l1"])).map(candidateKey)).toEqual(["lot:l1"]);
    expect(pickedCandidates(all, new Set())).toEqual([]);
  });
});

describe("openComplaintIds", () => {
  it("keeps only complaints that are still open", () => {
    const complaints = [
      { id: "c1", status: "open" },
      { id: "c2", status: "linked" },
    ] as Complaint[];
    expect(openComplaintIds(suggestion("a", ["c1", "c2", "c9"]), complaints)).toEqual(["c1"]);
  });
});
