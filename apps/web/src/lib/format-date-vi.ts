// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0

/** "2026-12-05" (a service date from the API) as "05/12/2026". Anything else is returned unchanged. */
export function formatServiceDate(isoDate: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoDate);
  return match ? `${match[3]}/${match[2]}/${match[1]}` : isoDate;
}
