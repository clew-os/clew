// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { type Batch, fetchBlob } from "@clew/api-client";
import { useState } from "react";
import { getAccessToken } from "../../auth/keycloak-session";
import { Button } from "../../components/ui-primitives";
import { ViolationBanner } from "../../components/violation-banner";

/**
 * Mẫu 2 (cooking record) as PDF. The endpoint needs the bearer header, so a plain link
 * cannot open it: fetch the PDF as a blob and hand it to the browser as a download.
 */
export function PrintForm2Button({ batch }: { batch: Batch }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();

  async function download() {
    setBusy(true);
    setError(undefined);
    try {
      const pdf = await fetchBlob(`/api/v1/forms/2/${batch.id}.pdf`, getAccessToken);
      const url = URL.createObjectURL(pdf);
      const link = document.createElement("a");
      link.href = url;
      link.download = `mau-2-${batch.batch_code}.pdf`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 60_000); // keep it alive while the browser saves it
    } catch (cause) {
      setError(cause);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-3 space-y-2">
      <Button variant="secondary" busy={busy} onClick={() => void download()}>
        Tải Mẫu 2 (PDF)
      </Button>
      <ViolationBanner error={error} />
    </div>
  );
}
