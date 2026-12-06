// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { type ApiError, type ComplaintParseResult, unwrap } from "@clew/api-client";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "./api-client-instance";
import { useWrite } from "./use-write";

// Everything the local model touches. Results are suggestions or drafts; nothing here saves on its own.

/** "AI điền sẵn": read-only on the server (nothing is stored), so no cache refresh afterwards. */
export const useParseComplaintText = () =>
  useMutation<ComplaintParseResult, ApiError, string>({
    mutationFn: (text) => unwrap(api.POST("/api/v1/complaints/parse-text", { body: { text } })),
  });

/** One block per notified delivery point: its meals, its draft and its approved message. */
export const useCustomerMessages = (incidentId: string, enabled: boolean) =>
  useQuery({
    queryKey: ["customer-messages", incidentId],
    enabled,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/incidents/{incident_id}/customer-messages", { params: { path: { incident_id: incidentId } } }),
      ),
    staleTime: 5_000,
  });

type NoticeRef = { incidentId: string; noticeId: string };
const noticePath = (v: NoticeRef) => ({ path: { incident_id: v.incidentId, notice_id: v.noticeId } });

export const useDraftCustomerMessage = () =>
  useWrite((v: NoticeRef) =>
    unwrap(api.POST("/api/v1/incidents/{incident_id}/customer-messages/{notice_id}/draft", { params: noticePath(v) })),
  );

export const useSaveCustomerMessage = () =>
  useWrite((v: NoticeRef & { text: string; contentBasis: string }) =>
    unwrap(
      api.PUT("/api/v1/incidents/{incident_id}/customer-messages/{notice_id}", {
        params: noticePath(v),
        body: { text: v.text, content_basis: v.contentBasis },
      }),
    ),
  );

/** Sends the text QA read: the server refuses (409) if it was re-drafted or the notice changed meanwhile. */
export const useApproveCustomerMessage = () =>
  useWrite((v: NoticeRef & { text: string }) =>
    unwrap(
      api.POST("/api/v1/incidents/{incident_id}/customer-messages/{notice_id}/approve", {
        params: noticePath(v),
        body: { text: v.text },
      }),
    ),
  );

export const useShiftSummary = (date: string) =>
  useQuery({
    queryKey: ["shift-summary", date],
    queryFn: () => unwrap(api.GET("/api/v1/reports/shift-summary", { params: { query: { date } } })),
    staleTime: 15_000,
  });

/** What is still open right now (not tied to a day); refetched often because people close items all day. */
export const useOpenItems = () =>
  useQuery({
    queryKey: ["open-items"],
    queryFn: () => unwrap(api.GET("/api/v1/reports/open-items")),
    staleTime: 15_000,
  });
