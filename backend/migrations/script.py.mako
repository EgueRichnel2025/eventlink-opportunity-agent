"""${message}

Revision ID: ${up_revision}
Revises: ${', '.join(down_revision) if isinstance(down_revision, (tuple, list)) else (down_revision or 'None')}
Create Date: ${create_date}
"""

from typing import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = ${repr(up_revision)}
down_revision: str | None = ${repr(down_revision)}
branch_labels: str | Sequence[str] | None = ${repr(branch_labels)}
depends_on: str | Sequence[str] | None = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
