# SPDX-FileCopyrightText: The Clew Authors
# SPDX-License-Identifier: Apache-2.0
"""incident: draft and approved message to customers (shown on their recall/hold notices)

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("incident", sa.Column("customer_message_draft", sa.Text(), nullable=True))
    op.add_column("incident", sa.Column("customer_message_model", sa.String(length=60), nullable=True))
    op.add_column("incident", sa.Column("customer_message_final", sa.Text(), nullable=True))
    op.add_column("incident", sa.Column("customer_message_approved_by", sa.String(length=100), nullable=True))
    op.add_column("incident", sa.Column("customer_message_approved_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    for column in (
        "customer_message_approved_at",
        "customer_message_approved_by",
        "customer_message_final",
        "customer_message_model",
        "customer_message_draft",
    ):
        op.drop_column("incident", column)
