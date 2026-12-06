// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { PORTAL_SHIPMENT_STATUS_LABELS_VI, portalNoticeLabel } from "./labels-vi";

describe("portal wording for a truck that will not arrive", () => {
  it("says held and disposed trucks are not delivered", () => {
    expect(PORTAL_SHIPMENT_STATUS_LABELS_VI.held).toBe("Không giao - đang giữ tại bếp");
    expect(PORTAL_SHIPMENT_STATUS_LABELS_VI.disposed).toBe("Không giao - đã hủy tại bếp");
  });

  it("notices use the same words as the deliveries page for the same status", () => {
    expect(portalNoticeLabel("hold", "held")).toBe(PORTAL_SHIPMENT_STATUS_LABELS_VI.held);
    expect(portalNoticeLabel("hold", "disposed")).toBe(PORTAL_SHIPMENT_STATUS_LABELS_VI.disposed);
    expect(portalNoticeLabel("hold", undefined)).toBe(PORTAL_SHIPMENT_STATUS_LABELS_VI.held);
    expect(portalNoticeLabel("hold", null)).toBe(PORTAL_SHIPMENT_STATUS_LABELS_VI.held);
  });

  it("recalled food is told apart from food held in the kitchen", () => {
    expect(portalNoticeLabel("recall", "delivered")).toBe("Thu hồi - không sử dụng");
  });
});
