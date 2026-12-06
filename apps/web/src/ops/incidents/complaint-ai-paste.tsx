// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { ComplaintParseResult } from "@clew/api-client";
import { useState } from "react";
import { useParseComplaintText } from "../../api/ai-api";
import { Badge, Button, Field } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";

/**
 * Paste a Zalo message or call notes, then "AI điền sẵn". The model only suggests values for the form
 * below; nothing is submitted, and the pasted text itself goes to the description as evidence.
 */
export function ComplaintAiPaste({
  onResult,
  missing,
}: {
  onResult: (result: ComplaintParseResult, pastedText: string) => void;
  /** Vietnamese names of the fields the last run could not fill. */
  missing: string[];
}) {
  const parse = useParseComplaintText();
  const [text, setText] = useState("");

  return (
    <div className="mb-4 space-y-3 rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200">
      <Field label="Dán tin nhắn (Zalo, ghi chú cuộc gọi)">
        <textarea
          className="min-h-24 w-full rounded-lg border border-slate-400 bg-white p-3 text-lg"
          value={text}
          maxLength={2000}
          onChange={(e) => setText(e.target.value)}
        />
      </Field>
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant="secondary"
          busy={parse.isPending}
          disabled={text.trim().length < 3}
          onClick={() => parse.mutate(text.trim(), { onSuccess: (r) => onResult(r, text.trim()) })}
        >
          AI điền sẵn
        </Button>
        <Badge tone="yellow">AI chỉ gợi ý - kiểm tra lại trước khi ghi nhận</Badge>
      </div>
      {parse.isSuccess && missing.length > 0 && (
        <p role="status" className="text-base text-slate-700">AI chưa điền được: {missing.join(", ")}. Điền tay các ô này.</p>
      )}
      <ViolationBanner error={parse.error} />
    </div>
  );
}
