"""add encrypted per-user Kindle settings

Revision ID: fe315edf4933
Revises: 62c31a6df1a0
Create Date: 2026-12-23 12:26:56.034754

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'fe315edf4933'
down_revision: Union[str, None] = '62c31a6df1a0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("kindle_settings", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "kindle_settings")
