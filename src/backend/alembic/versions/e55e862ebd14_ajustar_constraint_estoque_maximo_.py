"""ajustar constraint estoque_maximo permite zero

Revision ID: e55e862ebd14
Revises: f4e5d6c7b8a9
Create Date: 2026-11-30 09:53:02.713718
"""
from alembic import op
import sqlalchemy as sa


revision = 'e55e862ebd14'
down_revision = 'f4e5d6c7b8a9'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE estoque_produtos DROP CONSTRAINT ck_produtos_estoque_max_min"
    )
    op.execute(
        "ALTER TABLE estoque_produtos "
        "ADD CONSTRAINT ck_produtos_estoque_max_min "
        "CHECK (estoque_maximo = 0 OR estoque_maximo >= estoque_minimo)"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE estoque_produtos DROP CONSTRAINT ck_produtos_estoque_max_min"
    )
    op.execute(
        "ALTER TABLE estoque_produtos "
        "ADD CONSTRAINT ck_produtos_estoque_max_min "
        "CHECK (estoque_maximo >= estoque_minimo)"
    )
