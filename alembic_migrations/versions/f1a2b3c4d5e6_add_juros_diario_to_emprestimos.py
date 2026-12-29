"""add_juros_diario_to_emprestimos

Revision ID: f1a2b3c4d5e6
Revises: e7f8a9b0c1d2
Create Date: 2026-12-29 09:46:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f1a2b3c4d5e6'
down_revision: Union[str, Sequence[str], None] = 'e7f8a9b0c1d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('emprestimos', sa.Column('cobrar_juros_diario', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('emprestimos', sa.Column('valor_juros_diario', sa.Float(), nullable=False, server_default='0'))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('emprestimos', 'valor_juros_diario')
    op.drop_column('emprestimos', 'cobrar_juros_diario')

