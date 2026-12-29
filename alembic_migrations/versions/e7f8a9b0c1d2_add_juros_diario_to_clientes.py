"""add_juros_diario_to_clientes

Revision ID: e7f8a9b0c1d2
Revises: d4a1b2c3e4f5
Create Date: 2026-12-29 09:35:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e7f8a9b0c1d2'
down_revision: Union[str, Sequence[str], None] = 'd4a1b2c3e4f5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('clientes', sa.Column('cobrar_juros_diario', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('clientes', sa.Column('valor_juros_diario', sa.Float(), nullable=False, server_default='0'))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('clientes', 'valor_juros_diario')
    op.drop_column('clientes', 'cobrar_juros_diario')

