// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { type FileArea, useFileBlobUrl } from "../api/use-file-blob-url";

function Photo({ area, fileId, index }: { area: FileArea; fileId: string; index: number }) {
  const file = useFileBlobUrl(area, fileId);
  const label = `Ảnh đính kèm ${index + 1}`;
  if (file.error) return <span className="text-base text-red-800">{label}: không tải được</span>;
  if (!file.url) return <span className="text-base text-slate-600">{label}: đang tải...</span>;
  const isImage = file.type?.startsWith("image/");
  return (
    <a
      href={file.url}
      target="_blank"
      rel="noreferrer"
      aria-label={`${label}, mở ảnh đầy đủ`}
      className="flex min-h-12 items-center justify-center overflow-hidden rounded-lg border border-slate-400 bg-slate-50 text-base font-semibold text-blue-800 underline"
    >
      {isImage ? <img src={file.url} alt={label} className="size-20 object-cover" /> : <span className="px-3">Tệp đính kèm {index + 1}</span>}
    </a>
  );
}

/** Thumbnails of the photos sent with a complaint; each opens full size in a new tab. */
export function ComplaintPhotos({ area, fileIds }: { area: FileArea; fileIds: readonly string[] }) {
  if (fileIds.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-2" aria-label="Ảnh đính kèm">
      {fileIds.map((id, i) => (
        <li key={id}>
          <Photo area={area} fileId={id} index={i} />
        </li>
      ))}
    </ul>
  );
}
