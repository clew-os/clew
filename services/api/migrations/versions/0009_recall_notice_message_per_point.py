# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""recall_notice: the kitchen's message per delivery point (replaces one message per incident)

One text for every customer could not say anything about a customer's own meals, so it only
repeated the notice. Each notice now carries its own draft and approved text, each with the
sha256 of the notice content it was written for.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

NOTICE_COLUMNS = (
    ("message_draft", sa.Text()),
    ("message_model", sa.String(length=60)),
    ("message_draft_basis", sa.String(length=64)),
    ("message_final", sa.Text()),
    ("message_final_basis", sa.String(length=64)),
    ("message_approved_by", sa.String(length=100)),
    ("message_approved_at", sa.DateTime(timezone=True)),
)
INCIDENT_COLUMNS = (
    ("customer_message_draft", sa.Text()),
    ("customer_message_model", sa.String(length=60)),
    ("customer_message_final", sa.Text()),
    ("customer_message_approved_by", sa.String(length=100)),
    ("customer_message_approved_at", sa.DateTime(timezone=True)),
)


def upgrade() -> None:
    for name, type_ in NOTICE_COLUMNS:
        op.add_column("recall_notice", sa.Column(name, type_, nullable=True))
    for name, _ in INCIDENT_COLUMNS:
        op.drop_column("incident", name)


def downgrade() -> None:
    for name, type_ in INCIDENT_COLUMNS:
        op.add_column("incident", sa.Column(name, type_, nullable=True))
    for name, _ in reversed(NOTICE_COLUMNS):
        op.drop_column("recall_notice", name)
