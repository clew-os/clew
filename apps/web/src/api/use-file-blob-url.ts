// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { fetchBlob } from "@clew/api-client";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { getAccessToken } from "../auth/keycloak-session";

/** Staff read any file here; a customer reads only the files of their own organization. */
export type FileArea = "ops" | "portal";

export const filePath = (area: FileArea, fileId: string): string =>
  area === "portal" ? `/api/v1/portal/files/${fileId}` : `/api/v1/files/${fileId}`;

/**
 * Files need the bearer header, so an <img src> cannot load them directly: fetch the file as a blob
 * and show it through an object URL (revoked on unmount). `type` is the content type the server sent.
 */
export function useFileBlobUrl(area: FileArea, fileId: string): { url?: string; type?: string; error: boolean } {
  const blob = useQuery({
    queryKey: ["file-blob", area, fileId],
    queryFn: () => fetchBlob(filePath(area, fileId), getAccessToken),
    staleTime: Number.POSITIVE_INFINITY, // a stored file never changes
  });
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    if (!blob.data) return;
    const objectUrl = URL.createObjectURL(blob.data);
    setUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [blob.data]);
  return { url, type: blob.data?.type, error: blob.isError };
}
