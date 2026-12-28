"""use binary collation for employee display name uniqueness

Revision ID: 0002_employee_binary
Revises: 0001_initial
Create Date: 2026-12-16
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_employee_binary"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "employees",
        "display_name_key",
        existing_type=sa.String(length=80),
        type_=sa.String(length=80, collation="utf8mb4_bin"),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "employees",
        "display_name_key",
        existing_type=sa.String(length=80, collation="utf8mb4_bin"),
        type_=sa.String(length=80, collation="utf8mb4_0900_ai_ci"),
        existing_nullable=False,
    )
