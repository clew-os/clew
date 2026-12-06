// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import type { KitchenMessage } from "@clew/api-client";
import { useBusinessClock } from "../layout/business-clock";

/** "Lời nhắn từ bếp": the text QA approved for customers, with who approved it and when. */
export function PortalKitchenMessage({ message }: { message: KitchenMessage }) {
  const clock = useBusinessClock();
  return (
    <section aria-label="Lời nhắn từ bếp" className="mb-3 rounded-lg bg-blue-50 p-3 ring-1 ring-blue-300">
      <h3 className="text-lg font-bold">Lời nhắn từ bếp</h3>
      <p className="mt-1 whitespace-pre-line text-lg">{message.text}</p>
      <p className="mt-2 text-base text-slate-700">
        Duyệt bởi {message.approved_by} lúc {clock.dateTime(message.approved_at)}
      </p>
    </section>
  );
}
