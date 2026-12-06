// SPDX-FileCopyrightText: The Clew Authors
// SPDX-License-Identifier: Apache-2.0
import { describe, expect, it } from "vitest";
import { areaForRoles, canDo, homePathForRoles, roleLabelsVi } from "./roles";

describe("role routing", () => {
  it("sends internal roles to /ops and customer staff to /portal", () => {
    expect(areaForRoles(["offline_access", "qa"])).toBe("ops");
    expect(areaForRoles(["customer_staff"])).toBe("portal");
    expect(areaForRoles(["offline_access"])).toBeNull();
  });

  it("sends the platform admin to /admin, and ops/portal roles win when combined", () => {
    expect(areaForRoles(["sysadmin"])).toBe("admin");
    expect(homePathForRoles(["default-roles-clew", "sysadmin"])).toBe("/admin");
    expect(areaForRoles(["sysadmin", "qa"])).toBe("ops");
    expect(areaForRoles(["sysadmin", "customer_staff"])).toBe("portal");
    expect(roleLabelsVi(["sysadmin"])).toEqual(["Quản trị hệ thống"]);
  });

  it("picks a home screen per role", () => {
    expect(homePathForRoles(["procurement"])).toBe("/ops/receiving");
    expect(homePathForRoles(["chef"])).toBe("/ops/cooking");
    expect(homePathForRoles(["qa"])).toBe("/ops/samples");
    expect(homePathForRoles(["driver"])).toBe("/ops/dispatch");
    expect(homePathForRoles(["director"])).toBe("/ops/receiving");
    expect(homePathForRoles(["customer_staff"])).toBe("/portal");
    expect(homePathForRoles([])).toBeNull();
  });

  it("mirrors the who-may-do-what table", () => {
    expect(canDo(["qa"], "discardSample")).toBe(true);
    expect(canDo(["chef"], "discardSample")).toBe(false);
    expect(canDo(["chef"], "cook")).toBe(true);
    expect(canDo(["driver"], "dispatch")).toBe(true);
    expect(canDo(["driver"], "addShipmentItem")).toBe(false);
    expect(canDo(["procurement"], "receive")).toBe(true);
    expect(canDo(["qa"], "disposeShipment")).toBe(true);
    for (const role of ["chef", "driver", "approver", "cskh", "procurement", "director"]) {
      expect(canDo([role], "disposeShipment")).toBe(false);
    }
  });

  it("gates the incident, cold-chain and audit actions", () => {
    expect(canDo(["cskh"], "complaintIntake")).toBe(true);
    expect(canDo(["cskh"], "openIncident")).toBe(false);
    expect(canDo(["qa"], "confirmSuspects")).toBe(true);
    expect(canDo(["qa"], "approveClose")).toBe(false);
    expect(canDo(["approver"], "approveClose")).toBe(true);
    expect(canDo(["qa"], "acknowledgeAlert")).toBe(true);
    expect(canDo(["director"], "viewAudit")).toBe(true);
    expect(canDo(["chef"], "viewAudit")).toBe(false);
  });

  it("hides Keycloak default roles in the header", () => {
    expect(roleLabelsVi(["default-roles-clew", "chef", "uma_authorization"])).toEqual(["Bếp trưởng"]);
  });

  it("gates the AI helpers by role", () => {
    expect(canDo(["cskh"], "complaintAiFill")).toBe(true);
    expect(canDo(["qa"], "complaintAiFill")).toBe(true);
    expect(canDo(["chef"], "complaintAiFill")).toBe(false);
    expect(canDo(["qa"], "draftCustomerMessage")).toBe(true);
    expect(canDo(["approver"], "draftCustomerMessage")).toBe(false);
    for (const role of ["director", "qa", "approver"]) expect(canDo([role], "viewShiftSummary")).toBe(true);
    for (const role of ["chef", "cskh", "driver", "procurement"]) expect(canDo([role], "viewShiftSummary")).toBe(false);
  });
});
