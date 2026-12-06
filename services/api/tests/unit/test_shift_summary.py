# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""Shift summary: labels cover every blocking code; an open incident's stage follows the close flow."""

import pytest

from app.core.reason_codes import ReasonCode
from app.services.open_items import STAGE_LABEL_VI, incident_stage
from app.services.shift_summary_facts import REASON_LABEL_VI


def test_every_blocking_reason_code_has_a_vietnamese_label():
    blocking = {c.value for c in ReasonCode if c.value[:2] in ("P1", "P2", "P3", "P4", "P5")}
    blocking -= {ReasonCode.P1_SUPPLIER_CERT_EXPIRING.value}  # a warning: never logged as a block
    assert blocking == set(REASON_LABEL_VI)


@pytest.mark.parametrize(
    ("pending", "locked", "report", "stage"),
    [
        (True, True, "final", "close_pending"),
        (True, False, None, "close_pending"),  # a pending request wins over everything else
        (False, False, None, "not_locked"),
        (False, False, "final", "not_locked"),  # no lock beats an approved report
        (False, True, None, "report_unapproved"),
        (False, True, "final", "ready_to_close"),
    ],
)
def test_incident_stage_follows_the_close_flow(pending, locked, report, stage):
    assert incident_stage(pending, locked, report) == (stage, STAGE_LABEL_VI[stage])
