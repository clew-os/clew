# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""P5: an incident closes only after its report is approved, then by two people."""

from app.core.reason_codes import ReasonCode as RC
from app.rules.rule_result import RuleResult


def check_close_request(incident_code: str, report_approved: bool) -> RuleResult:
    """QA may ask to close only when the approved report states what was done."""
    r = RuleResult()
    if not report_approved:
        r.block("P5", RC.P5_REPORT_NOT_APPROVED, incident=incident_code)
    return r
