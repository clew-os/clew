// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0

/**
 * A short green line next to a form saying what the last click created (and its code), because the form
 * empties itself and the new card may be out of view. Renders nothing without a message.
 */
export function SuccessLine({ message }: { message: string | undefined }) {
  if (!message) return null;
  return (
    <p role="status" className="mt-3 rounded-lg bg-green-50 p-3 text-lg font-semibold text-green-900">
      {message}
    </p>
  );
}
