# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Customers' complaint photos (they may show children) are visible inside the company only to
the roles that handle complaints and incidents."""

import uuid
from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest

from app.core.authorization import sees_customer_photos
from app.core.principal import Principal
from app.schemas.incident import ComplaintOut


def principal(*roles: str) -> Principal:
    return Principal(sub="t", username="t", roles=frozenset(roles), org_aliases=frozenset())


@pytest.mark.parametrize(
    ("roles", "sees"),
    [
        (("cskh",), True),
        (("qa",), True),
        (("approver",), True),
        (("chef",), False),
        (("driver",), False),
        (("procurement",), False),
        (("director",), False),
        (("sysadmin",), False),
        (("chef", "qa"), True),
    ],
)
def test_only_complaint_and_incident_roles_see_photos(roles, sees):
    assert sees_customer_photos(principal(*roles)) is sees


def complaint(file_ids: list[uuid.UUID]) -> SimpleNamespace:
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid.uuid4(),
        code="PA-1",
        customer_org_id=uuid.uuid4(),
        delivery_point_id=uuid.uuid4(),
        channel="portal",
        service_date=date(2026, 12, 6),
        meal_slot="lunch",
        affected_count=2,
        description="đau bụng",
        status="open",
        reported_by="truong-a",
        sla_due_at=now,
        sla_breached=False,
        created_at=now,
        file_ids=file_ids,
    )


def test_photo_ids_are_dropped_for_other_roles_and_kept_otherwise():
    photo = uuid.uuid4()
    row = complaint([photo])
    assert ComplaintOut.for_viewer(row, photos=True).file_ids == [photo]
    hidden = ComplaintOut.for_viewer(row, photos=False)
    assert hidden.file_ids == [] and hidden.description == "đau bụng"  # the complaint itself stays visible
    assert row.file_ids == [photo]  # the stored row is untouched
