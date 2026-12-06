# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Default-deny authorization.

Every route hangs under one of four parent routers, each gated by a role
check: internal staff, customer portal, machine (sensor), or platform admin
(sysadmin, /api/v1/admin). The audiences are disjoint: a sysadmin has no
business-data access and no business role has admin access. A CI test calls
every route with the wrong roles and fails if any answers anything but 403.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from fastapi import APIRouter, Depends

from app.core.authentication import CurrentPrincipal
from app.core.errors import AppError
from app.core.principal import CUSTOMER_ROLE, INTERNAL_ROLES, SENSOR_ROLE, SYSADMIN_ROLE, Principal
from app.core.reason_codes import ReasonCode


def require_any_role(roles: Iterable[str]) -> Callable[[Principal], Principal]:
    allowed = frozenset(roles)

    def dependency(principal: CurrentPrincipal) -> Principal:
        if not principal.roles & allowed:
            raise AppError(403, ReasonCode.FORBIDDEN, "Missing required role", details={"required": sorted(allowed)})
        return principal

    dependency.allowed_roles = allowed  # type: ignore[attr-defined]  # read by the route-role test
    return dependency


@dataclass(frozen=True)
class OrgScope:
    """Which customer organizations the caller may see. `all_orgs` = internal staff."""

    all_orgs: bool
    aliases: frozenset[str]

    def allows(self, org_alias: str | None) -> bool:
        if self.all_orgs:
            return True
        return org_alias is not None and org_alias in self.aliases


def org_scope(principal: Principal) -> OrgScope:
    """The single place that turns a principal into a data-visibility scope."""
    if principal.is_internal:
        return OrgScope(all_orgs=True, aliases=frozenset())
    if CUSTOMER_ROLE in principal.roles:
        return OrgScope(all_orgs=False, aliases=principal.org_aliases)
    return OrgScope(all_orgs=False, aliases=frozenset())


# Customers' complaint photos may show children who fell ill: only the people who handle complaints
# and incidents see them (not the kitchen, drivers, procurement or the director).
CUSTOMER_PHOTO_ROLES = frozenset({"cskh", "qa", "approver"})


def sees_customer_photos(principal: Principal) -> bool:
    return bool(principal.roles & CUSTOMER_PHOTO_ROLES)


require_internal = require_any_role(INTERNAL_ROLES)
require_customer = require_any_role({CUSTOMER_ROLE})
require_sensor = require_any_role({SENSOR_ROLE})
require_sysadmin = require_any_role({SYSADMIN_ROLE})


def internal_router(*, dependencies=(), **kwargs) -> APIRouter:
    return APIRouter(dependencies=[Depends(require_internal), *dependencies], **kwargs)


def portal_router(*, dependencies=(), **kwargs) -> APIRouter:
    return APIRouter(dependencies=[Depends(require_customer), *dependencies], **kwargs)


def sensor_router(*, dependencies=(), **kwargs) -> APIRouter:
    return APIRouter(dependencies=[Depends(require_sensor), *dependencies], **kwargs)


def admin_router(*, dependencies=(), **kwargs) -> APIRouter:
    return APIRouter(dependencies=[Depends(require_sysadmin), *dependencies], **kwargs)
