// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { ApiError, messageForCode } from "@clew/api-client";
import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Button } from "./ui-primitives";

/**
 * Loading / error / content switch for a query, all in Vietnamese. A failed background refetch keeps the
 * content on screen (with the error above it), so forms being filled in are not thrown away.
 */
export function QueryBoundary<T>(props: { query: UseQueryResult<T>; children: (data: T) => ReactNode }) {
  const { query } = props;
  if (query.isPending) {
    return <p className="p-4 text-lg text-slate-600">Đang tải dữ liệu...</p>;
  }
  const failed = query.isError && (
    <div role="alert" className="mb-3 flex flex-wrap items-center gap-3 rounded-xl bg-red-50 p-4 text-red-900">
      <p className="text-lg">{messageForCode(query.error instanceof ApiError ? query.error.code : "")}</p>
      <Button variant="secondary" onClick={() => void query.refetch()}>
        Tải lại
      </Button>
    </div>
  );
  if (query.data === undefined) return failed;
  return (
    <>
      {failed}
      {props.children(query.data)}
    </>
  );
}
