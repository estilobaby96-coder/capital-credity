"""add_emprestimo_videos

Revision ID: d4a1b2c3e4f5
Revises: c9acc972cbef
Create Date: 2026-12-29 08:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4a1b2c3e4f5'
down_revision: Union[str, Sequence[str], None] = 'c9acc972cbef'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'emprestimo_videos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('emprestimo_id', sa.Integer(), nullable=False),
        sa.Column('cliente_id', sa.Integer(), nullable=False),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('content_type', sa.String(length=100), nullable=False, server_default='video/mp4'),
        sa.Column('total_size', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_chunks', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=True),
        sa.ForeignKeyConstraint(['cliente_id'], ['clientes.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['emprestimo_id'], ['emprestimos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('emprestimo_id')
    )
    op.create_index(op.f('ix_emprestimo_videos_id'), 'emprestimo_videos', ['id'], unique=False)
    op.create_index(op.f('ix_emprestimo_videos_emprestimo_id'), 'emprestimo_videos', ['emprestimo_id'], unique=True)
    op.create_index(op.f('ix_emprestimo_videos_cliente_id'), 'emprestimo_videos', ['cliente_id'], unique=False)

    op.create_table(
        'emprestimo_video_chunks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('video_id', sa.Integer(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('data', sa.LargeBinary(), nullable=False),
        sa.ForeignKeyConstraint(['video_id'], ['emprestimo_videos.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_emprestimo_video_chunks_id'), 'emprestimo_video_chunks', ['id'], unique=False)
    op.create_index(op.f('ix_emprestimo_video_chunks_video_id'), 'emprestimo_video_chunks', ['video_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_emprestimo_video_chunks_video_id'), table_name='emprestimo_video_chunks')
    op.drop_index(op.f('ix_emprestimo_video_chunks_id'), table_name='emprestimo_video_chunks')
    op.drop_table('emprestimo_video_chunks')
    op.drop_index(op.f('ix_emprestimo_videos_cliente_id'), table_name='emprestimo_videos')
    op.drop_index(op.f('ix_emprestimo_videos_emprestimo_id'), table_name='emprestimo_videos')
    op.drop_index(op.f('ix_emprestimo_videos_id'), table_name='emprestimo_videos')
    op.drop_table('emprestimo_videos')

