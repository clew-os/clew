// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0

/** Title of an incident opened from one complaint: "Phản ánh PA-… - <điểm giao>". */
export const incidentTitleForComplaint = (complaintCode: string, pointName: string): string =>
  `Phản ánh ${complaintCode} - ${pointName}`;
