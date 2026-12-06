// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { type ApiError, type ComplaintParseResult, type ShiftDraft, unwrap } from "@clew/api-client";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "./api-client-instance";
import { useWrite } from "./use-write";

// Everything the local model touches. Results are suggestions or drafts; nothing here saves on its own.

/** "AI điền sẵn": read-only on the server (nothing is stored), so no cache refresh afterwards. */
export const useParseComplaintText = () =>
  useMutation<ComplaintParseResult, ApiError, string>({
    mutationFn: (text) => unwrap(api.POST("/api/v1/complaints/parse-text", { body: { text } })),
  });

export const useCustomerMessage = (incidentId: string, enabled: boolean) =>
  useQuery({
    queryKey: ["customer-message", incidentId],
    enabled,
    queryFn: () =>
      unwrap(api.GET("/api/v1/incidents/{incident_id}/customer-message", { params: { path: { incident_id: incidentId } } })),
    staleTime: 5_000,
  });

export const useDraftCustomerMessage = () =>
  useWrite((incidentId: string) =>
    unwrap(
      api.POST("/api/v1/incidents/{incident_id}/customer-message/draft", { params: { path: { incident_id: incidentId } } }),
    ),
  );

export const useSaveCustomerMessage = () =>
  useWrite((v: { incidentId: string; text: string }) =>
    unwrap(
      api.PUT("/api/v1/incidents/{incident_id}/customer-message", {
        params: { path: { incident_id: v.incidentId } },
        body: { text: v.text },
      }),
    ),
  );

/** Sends the text QA read: the server refuses (409) if someone re-drafted it in the meantime. */
export const useApproveCustomerMessage = () =>
  useWrite(({ incidentId, text }: { incidentId: string; text: string }) =>
    unwrap(
      api.POST("/api/v1/incidents/{incident_id}/customer-message/approve", {
        params: { path: { incident_id: incidentId } },
        body: { text },
      }),
    ),
  );

export const useShiftSummary = (date: string) =>
  useQuery({
    queryKey: ["shift-summary", date],
    queryFn: () => unwrap(api.GET("/api/v1/reports/shift-summary", { params: { query: { date } } })),
    staleTime: 15_000,
  });

/** The paragraph is not stored: it lives in the page's state only. */
export const useDraftShiftSummary = () =>
  useMutation<ShiftDraft, ApiError, string>({
    mutationFn: (date) => unwrap(api.POST("/api/v1/reports/shift-summary/draft", { params: { query: { date } } })),
  });
