"""convenios e pagamentos

Revision ID: a1b2c3d4e5f6
Revises: a9c8b7d6e5f4
Create Date: 2026-11-28 12:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'a1b2c3d4e5f6'
down_revision = 'a9c8b7d6e5f4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('convenios',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=120), nullable=False),
        sa.Column('nome_busca', sa.String(length=120), nullable=False),
        sa.Column('codigo_ans', sa.String(length=6), nullable=False),
        sa.Column('ativo', sa.Boolean(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("codigo_ans ~ '^[0-9]{6}$'", name='ck_convenios_ans'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('codigo_ans', name='uq_convenios_codigo_ans'),
    )
    op.create_index('ix_convenios_nome_busca', 'convenios', ['nome_busca'])
    op.create_table('planos_convenio',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('convenio_id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=120), nullable=False),
        sa.Column('nome_busca', sa.String(length=120), nullable=False),
        sa.Column('ativo', sa.Boolean(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['convenio_id'], ['convenios.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('convenio_id', 'nome_busca', name='uq_planos_convenio'),
    )
    op.create_index('ix_planos_convenio_convenio_id', 'planos_convenio', ['convenio_id'])
    op.create_table('convenio_unidade',
        sa.Column('convenio_id', sa.Integer(), nullable=False),
        sa.Column('unidade_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['convenio_id'], ['convenios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unidade_id'], ['unidades.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('convenio_id', 'unidade_id'),
    )
    op.create_table('profissional_convenio',
        sa.Column('profissional_id', sa.Integer(), nullable=False),
        sa.Column('convenio_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['convenio_id'], ['convenios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['profissional_id'], ['profissionais.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('profissional_id', 'convenio_id'),
    )
    op.create_table('carteirinhas',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('paciente_id', sa.Integer(), nullable=False),
        sa.Column('convenio_id', sa.Integer(), nullable=False),
        sa.Column('plano_id', sa.Integer(), nullable=False),
        sa.Column('numero', sa.String(length=30), nullable=False),
        sa.Column('validade', sa.Date(), nullable=False),
        sa.Column('ativa', sa.Boolean(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['convenio_id'], ['convenios.id']),
        sa.ForeignKeyConstraint(['paciente_id'], ['usuarios.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['plano_id'], ['planos_convenio.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('paciente_id', 'numero', name='uq_carteirinhas_numero'),
    )
    op.create_index('ix_carteirinhas_paciente_id', 'carteirinhas', ['paciente_id'])
    op.create_table('pagamentos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('consulta_id', sa.Integer(), nullable=False),
        sa.Column('forma', sa.String(length=20), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('valor_centavos', sa.Integer(), nullable=False),
        sa.Column('codigo_pix', sa.String(length=200), nullable=True),
        sa.Column('criado_em', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('pago_em', sa.DateTime(timezone=True), nullable=True),
        sa.Column('estornado_em', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("forma IN ('cartao','pix','dinheiro')", name='ck_pagamentos_forma'),
        sa.CheckConstraint("status IN ('pendente','pago','estornado')", name='ck_pagamentos_status'),
        sa.CheckConstraint('valor_centavos >= 0', name='ck_pagamentos_valor'),
        sa.ForeignKeyConstraint(['consulta_id'], ['consultas.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('consulta_id', name='uq_pagamentos_consulta'),
    )
    # consultas: convênio (carteirinha usada) e forma de pagamento restrita
    op.add_column('consultas', sa.Column('carteirinha_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_consultas_carteirinha_id', 'consultas', 'carteirinhas',
        ['carteirinha_id'], ['id'], ondelete='SET NULL',
    )
    op.create_check_constraint(
        'ck_consultas_forma_pagamento', 'consultas', "forma_pagamento IN ('particular','convenio')"
    )


def downgrade() -> None:
    op.drop_constraint('ck_consultas_forma_pagamento', 'consultas', type_='check')
    op.drop_constraint('fk_consultas_carteirinha_id', 'consultas', type_='foreignkey')
    op.drop_column('consultas', 'carteirinha_id')
    op.drop_table('pagamentos')
    op.drop_index('ix_carteirinhas_paciente_id', table_name='carteirinhas')
    op.drop_table('carteirinhas')
    op.drop_table('profissional_convenio')
    op.drop_table('convenio_unidade')
    op.drop_index('ix_planos_convenio_convenio_id', table_name='planos_convenio')
    op.drop_table('planos_convenio')
    op.drop_index('ix_convenios_nome_busca', table_name='convenios')
    op.drop_table('convenios')
