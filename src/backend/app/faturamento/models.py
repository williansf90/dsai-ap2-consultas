"""Modelos SQLAlchemy do módulo de faturamento de convênios (TISS).

Todas as tabelas são prefixadas com ``faturamento_``. Valores monetários são
armazenados em ``Numeric`` (Decimal) — nunca ``float``. O isolamento por
unidade/clínica é resolvido no backend a partir do usuário autenticado.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base

# Reexporta tuplas de domínio para uso nas constraints e documentação.
from app.faturamento.constants import (  # noqa: F401
    RESPONSABILIDADE_GLOSA,
    STATUS_AUTORIZACAO,
    STATUS_GLOSA,
    STATUS_IMPORTACAO,
    STATUS_LOTE,
    STATUS_RECEBIMENTO,
    STATUS_RECURSO,
    SITUACAO_GUIA,
    TIPO_ARQUIVO_IMPORTACAO,
    TIPO_GLOSA,
    TIPO_GUIA,
)


# ============================================================================
# Tabelas de honorários e catálogo TUSS
# ============================================================================

class TabelaHonorario(Base):
    """Tabela de valores contratados entre clínica e operadora/plano."""

    __tablename__ = "faturamento_tabelas_honorario"
    __table_args__ = (
        UniqueConstraint(
            "convenio_id", "plano_id", "unidade_id", "versao",
            name="uq_tabela_honorario_convenio_plano_unidade_versao",
        ),
        Index("ix_faturamento_tabelas_honorario_convenio_id", "convenio_id"),
        Index("ix_faturamento_tabelas_honorario_plano_id", "plano_id"),
        Index("ix_faturamento_tabelas_honorario_unidade_id", "unidade_id"),
        Index("ix_faturamento_tabelas_honorario_vigencia", "vigencia_inicial", "vigencia_final"),
        Index("ix_faturamento_tabelas_honorario_ativo", "ativo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True,
        comment="Nula quando a tabela se aplica a todas as unidades da clínica.",
    )
    convenio_id: Mapped[int] = mapped_column(
        ForeignKey("convenios.id", ondelete="CASCADE")
    )
    plano_id: Mapped[int] = mapped_column(
        ForeignKey("planos_convenio.id", ondelete="CASCADE")
    )
    nome: Mapped[str] = mapped_column(String(150))
    versao: Mapped[str] = mapped_column(String(30))
    vigencia_inicial: Mapped[date] = mapped_column(Date)
    vigencia_final: Mapped[date | None] = mapped_column(Date, nullable=True)
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    unidade = relationship("Unidade", lazy="joined")
    convenio = relationship("Convenio", lazy="joined")
    plano = relationship("PlanoConvenio", lazy="joined")
    itens: Mapped[list["ItemHonorario"]] = relationship(
        back_populates="tabela", cascade="all, delete-orphan", lazy="selectin"
    )


class ItemHonorario(Base):
    """Valor negociado de um procedimento dentro de uma tabela de honorários."""

    __tablename__ = "faturamento_item_honorario"
    __table_args__ = (
        UniqueConstraint(
            "tabela_honorario_id", "codigo_tuss",
            name="uq_item_honorario_tabela_codigo_tuss",
        ),
        CheckConstraint("valor_centavos >= 0", name="ck_item_honorario_valor_nao_negativo"),
        CheckConstraint("quantidade_maxima IS NULL OR quantidade_maxima > 0", name="ck_item_honorario_qtd_maxima"),
        Index("ix_faturamento_item_honorario_tabela_id", "tabela_honorario_id"),
        Index("ix_faturamento_item_honorario_codigo_tuss", "codigo_tuss"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tabela_honorario_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_tabelas_honorario.id", ondelete="CASCADE")
    )
    codigo_tuss: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(200))
    valor_centavos: Mapped[int] = mapped_column(Integer)
    quantidade_maxima: Mapped[int | None] = mapped_column(Integer, nullable=True)
    limite_periodo_dias: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aplica_plano: Mapped[bool] = mapped_column(default=True)
    aplica_profissional: Mapped[bool] = mapped_column(default=False)
    aplica_unidade: Mapped[bool] = mapped_column(default=False)
    aplica_especialidade: Mapped[bool] = mapped_column(default=False)
    ativo: Mapped[bool] = mapped_column(default=True)

    tabela: Mapped[TabelaHonorario] = relationship(back_populates="itens")


class CatalogoTUSS(Base):
    """Catálogo de procedimentos TUSS importado dos arquivos oficiais da ANS.

    Nunca é uma lista fictícia embutida no código.
    """

    __tablename__ = "faturamento_catalogo_tuss"
    __table_args__ = (
        UniqueConstraint("codigo_tuss", "versao_origem", name="uq_catalogo_tuss_codigo_versao"),
        CheckConstraint("length(codigo_tuss) >= 1", name="ck_catalogo_tuss_codigo_nao_vazio"),
        Index("ix_faturamento_catalogo_tuss_codigo_tuss", "codigo_tuss"),
        Index("ix_faturamento_catalogo_tuss_versao_origem", "versao_origem"),
        Index("ix_faturamento_catalogo_tuss_status", "status"),
        Index("ix_faturamento_catalogo_tuss_grupo_subgrupo", "grupo", "subgrupo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo_tuss: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(200))
    grupo: Mapped[str | None] = mapped_column(String(50), nullable=True)
    subgrupo: Mapped[str | None] = mapped_column(String(50), nullable=True)
    versao_origem: Mapped[str] = mapped_column(String(20))
    vigencia_inicial: Mapped[date | None] = mapped_column(Date, nullable=True)
    vigencia_final: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="ativo")  # ativo / descontinuado
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


# ============================================================================
# Autorizações
# ============================================================================

class Autorizacao(Base):
    """Solicitação de autorização de procedimento à operadora."""

    __tablename__ = "faturamento_autorizacao"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUS_AUTORIZACAO}", name="ck_autorizacao_status"),
        UniqueConstraint("numero_solicitacao", name="uq_autorizacao_numero_solicitacao"),
        Index("ix_faturamento_autorizacao_convenio_id", "convenio_id"),
        Index("ix_faturamento_autorizacao_plano_id", "plano_id"),
        Index("ix_faturamento_autorizacao_paciente_id", "paciente_id"),
        Index("ix_faturamento_autorizacao_consulta_id", "consulta_id"),
        Index("ix_faturamento_autorizacao_status", "status"),
        Index("ix_faturamento_autorizacao_protocolo", "protocolo"),
        Index("ix_faturamento_autorizacao_criado_em", "criado_em"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True
    )
    convenio_id: Mapped[int] = mapped_column(
        ForeignKey("convenios.id", ondelete="CASCADE")
    )
    plano_id: Mapped[int | None] = mapped_column(
        ForeignKey("planos_convenio.id", ondelete="CASCADE"), nullable=True
    )
    carteirinha_id: Mapped[int | None] = mapped_column(
        ForeignKey("carteirinhas.id", ondelete="SET NULL"), nullable=True
    )
    paciente_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE")
    )
    profissional_solicitante_id: Mapped[int | None] = mapped_column(
        ForeignKey("profissionais.id", ondelete="SET NULL"), nullable=True
    )
    profissional_executante_id: Mapped[int | None] = mapped_column(
        ForeignKey("profissionais.id", ondelete="SET NULL"), nullable=True
    )
    consulta_id: Mapped[int | None] = mapped_column(
        ForeignKey("consultas.id", ondelete="SET NULL"), nullable=True
    )
    numero_solicitacao: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20), default="rascunho")
    protocolo: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prazo_resposta: Mapped[date | None] = mapped_column(Date, nullable=True)
    resposta_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expirado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    unidade = relationship("Unidade", lazy="joined")
    convenio = relationship("Convenio", lazy="joined")
    plano = relationship("PlanoConvenio", lazy="joined")
    carteirinha = relationship("Carteirinha", lazy="joined")
    paciente = relationship("Usuario", foreign_keys=[paciente_id], lazy="joined")
    profissional_solicitante = relationship("Profissional", foreign_keys=[profissional_solicitante_id], lazy="joined")
    profissional_executante = relationship("Profissional", foreign_keys=[profissional_executante_id], lazy="joined")
    consulta = relationship("Consulta", lazy="joined")
    itens: Mapped[list["ItemAutorizacao"]] = relationship(
        back_populates="autorizacao", cascade="all, delete-orphan", lazy="selectin"
    )


class ItemAutorizacao(Base):
    """Procedimentos solicitados em uma autorização."""

    __tablename__ = "faturamento_item_autorizacao"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="ck_item_autorizacao_quantidade_positiva"),
        CheckConstraint("valor_solicitado_centavos >= 0", name="ck_item_autorizacao_valor_nao_negativo"),
        Index("ix_faturamento_item_autorizacao_autorizacao_id", "autorizacao_id"),
        Index("ix_faturamento_item_autorizacao_codigo_tuss", "codigo_tuss"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    autorizacao_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_autorizacao.id", ondelete="CASCADE")
    )
    codigo_tuss: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(200))
    quantidade: Mapped[int] = mapped_column(Integer)
    valor_solicitado_centavos: Mapped[int] = mapped_column(Integer)
    status_item: Mapped[str] = mapped_column(String(20), default="solicitado")

    autorizacao: Mapped[Autorizacao] = relationship(back_populates="itens")


# ============================================================================
# Guias de faturamento
# ============================================================================

class Guia(Base):
    """Guia de faturamento gerada a partir de atendimento realizado."""

    __tablename__ = "faturamento_guia"
    __table_args__ = (
        CheckConstraint(f"tipo_guia IN {TIPO_GUIA}", name="ck_guia_tipo_guia"),
        CheckConstraint(f"situacao IN {SITUACAO_GUIA}", name="ck_guia_situacao"),
        UniqueConstraint("numero_guia", name="uq_guia_numero_guia"),
        Index("ix_faturamento_guia_convenio_id", "convenio_id"),
        Index("ix_faturamento_guia_plano_id", "plano_id"),
        Index("ix_faturamento_guia_paciente_id", "paciente_id"),
        Index("ix_faturamento_guia_consulta_id", "consulta_id"),
        Index("ix_faturamento_guia_autorizacao_id", "autorizacao_id"),
        Index("ix_faturamento_guia_tipo_guia", "tipo_guia"),
        Index("ix_faturamento_guia_situacao", "situacao"),
        Index("ix_faturamento_guia_data_atendimento", "data_atendimento"),
        Index("ix_faturamento_guia_data_emissao", "data_emissao"),
        Index("ix_faturamento_guia_numero_guia", "numero_guia"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True
    )
    convenio_id: Mapped[int] = mapped_column(
        ForeignKey("convenios.id", ondelete="CASCADE")
    )
    plano_id: Mapped[int | None] = mapped_column(
        ForeignKey("planos_convenio.id", ondelete="CASCADE"), nullable=True
    )
    carteirinha_id: Mapped[int | None] = mapped_column(
        ForeignKey("carteirinhas.id", ondelete="SET NULL"), nullable=True
    )
    paciente_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE")
    )
    profissional_solicitante_id: Mapped[int | None] = mapped_column(
        ForeignKey("profissionais.id", ondelete="SET NULL"), nullable=True
    )
    profissional_executante_id: Mapped[int | None] = mapped_column(
        ForeignKey("profissionais.id", ondelete="SET NULL"), nullable=True
    )
    consulta_id: Mapped[int | None] = mapped_column(
        ForeignKey("consultas.id", ondelete="SET NULL"), nullable=True
    )
    autorizacao_id: Mapped[int | None] = mapped_column(
        ForeignKey("faturamento_autorizacao.id", ondelete="SET NULL"), nullable=True
    )
    numero_guia: Mapped[str] = mapped_column(String(50))
    tipo_guia: Mapped[str] = mapped_column(String(20))
    data_atendimento: Mapped[date] = mapped_column(Date)
    data_emissao: Mapped[date] = mapped_column(Date)
    situacao: Mapped[str] = mapped_column(String(20), default="aberta")
    valor_bruto_centavos: Mapped[int] = mapped_column(Integer, default=0)
    valor_aprovado_centavos: Mapped[int] = mapped_column(Integer, default=0)
    valor_glosado_centavos: Mapped[int] = mapped_column(Integer, default=0)
    cancelado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    motivo_cancelamento: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    unidade = relationship("Unidade", lazy="joined")
    convenio = relationship("Convenio", lazy="joined")
    plano = relationship("PlanoConvenio", lazy="joined")
    carteirinha = relationship("Carteirinha", lazy="joined")
    paciente = relationship("Usuario", foreign_keys=[paciente_id], lazy="joined")
    profissional_solicitante = relationship("Profissional", foreign_keys=[profissional_solicitante_id], lazy="joined")
    profissional_executante = relationship("Profissional", foreign_keys=[profissional_executante_id], lazy="joined")
    consulta = relationship("Consulta", lazy="joined")
    autorizacao = relationship("Autorizacao", lazy="joined")
    cancelado_por = relationship("Usuario", foreign_keys=[cancelado_por_id], lazy="joined")
    itens: Mapped[list["ItemGuia"]] = relationship(
        back_populates="guia", cascade="all, delete-orphan", lazy="selectin"
    )
    lotes: Mapped[list["GuiaLote"]] = relationship(
        back_populates="guia", cascade="all, delete-orphan", lazy="selectin"
    )


class ItemGuia(Base):
    """Item faturável de uma guia. Valores históricos gravados no momento da geração."""

    __tablename__ = "faturamento_item_guia"
    __table_args__ = (
        CheckConstraint("quantidade > 0", name="ck_item_guia_quantidade_positiva"),
        CheckConstraint("valor_unitario_centavos >= 0", name="ck_item_guia_unitario_nao_negativo"),
        CheckConstraint("valor_total_centavos >= 0", name="ck_item_guia_total_nao_negativo"),
        CheckConstraint("valor_aprovado_centavos >= 0", name="ck_item_guia_aprovado_nao_negativo"),
        CheckConstraint("valor_glosado_centavos >= 0", name="ck_item_guia_glosado_nao_negativo"),
        Index("ix_faturamento_item_guia_guia_id", "guia_id"),
        Index("ix_faturamento_item_guia_codigo_tuss", "codigo_tuss"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    guia_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_guia.id", ondelete="CASCADE")
    )
    codigo_tuss: Mapped[str] = mapped_column(String(20))
    descricao: Mapped[str] = mapped_column(String(200))
    versao_tabela: Mapped[str | None] = mapped_column(String(30), nullable=True)
    quantidade: Mapped[int] = mapped_column(Integer)
    valor_unitario_centavos: Mapped[int] = mapped_column(Integer)
    valor_total_centavos: Mapped[int] = mapped_column(Integer)
    valor_aprovado_centavos: Mapped[int] = mapped_column(Integer, default=0)
    valor_glosado_centavos: Mapped[int] = mapped_column(Integer, default=0)

    guia: Mapped[Guia] = relationship(back_populates="itens")


# ============================================================================
# Lotes de faturamento
# ============================================================================

class Lote(Base):
    """Lote de guias por operadora e competência."""

    __tablename__ = "faturamento_lote"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUS_LOTE}", name="ck_lote_status"),
        UniqueConstraint("numero_lote", name="uq_lote_numero_lote"),
        Index("ix_faturamento_lote_convenio_id", "convenio_id"),
        Index("ix_faturamento_lote_unidade_id", "unidade_id"),
        Index("ix_faturamento_lote_competencia", "competencia"),
        Index("ix_faturamento_lote_status", "status"),
        Index("ix_faturamento_lote_numero_lote", "numero_lote"),
        Index("ix_faturamento_lote_fechado_em", "fechado_em"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    convenio_id: Mapped[int] = mapped_column(
        ForeignKey("convenios.id", ondelete="CASCADE")
    )
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True
    )
    numero_lote: Mapped[str] = mapped_column(String(50))
    competencia: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    status: Mapped[str] = mapped_column(String(20), default="aberto")
    total_guias: Mapped[int] = mapped_column(Integer, default=0)
    total_itens: Mapped[int] = mapped_column(Integer, default=0)
    valor_bruto_centavos: Mapped[int] = mapped_column(Integer, default=0)
    valor_aprovado_centavos: Mapped[int] = mapped_column(Integer, default=0)
    valor_glosado_centavos: Mapped[int] = mapped_column(Integer, default=0)
    tiss_versao: Mapped[str | None] = mapped_column(String(20), nullable=True)
    arquivo_transmissao: Mapped[str | None] = mapped_column(String(500), nullable=True)
    hash_arquivo: Mapped[str | None] = mapped_column(String(128), nullable=True)
    protocolo_envio: Mapped[str | None] = mapped_column(String(100), nullable=True)
    data_envio: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    data_retorno: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    aceite_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejeicao_motivo: Mapped[str | None] = mapped_column(Text, nullable=True)
    fechado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reaberto_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    convenio = relationship("Convenio", lazy="joined")
    unidade = relationship("Unidade", lazy="joined")
    guias: Mapped[list["GuiaLote"]] = relationship(
        back_populates="lote", cascade="all, delete-orphan", lazy="selectin"
    )
    recebimentos: Mapped[list["Recebimento"]] = relationship(
        back_populates="lote", cascade="all, delete-orphan", lazy="selectin"
    )


class GuiaLote(Base):
    """Associação guia ↔ lote."""

    __tablename__ = "faturamento_guia_lote"
    __table_args__ = (
        UniqueConstraint("lote_id", "guia_id", name="uq_guia_lote_lote_guia"),
        Index("ix_faturamento_guia_lote_lote_id", "lote_id"),
        Index("ix_faturamento_guia_lote_guia_id", "guia_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_lote.id", ondelete="CASCADE")
    )
    guia_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_guia.id", ondelete="CASCADE")
    )

    lote: Mapped[Lote] = relationship(back_populates="guias")
    guia: Mapped[Guia] = relationship(back_populates="lotes")


# ============================================================================
# Glosas
# ============================================================================

class Glosa(Base):
    """Glosa por guia e item, recebida da operadora."""

    __tablename__ = "faturamento_glosa"
    __table_args__ = (
        CheckConstraint(f"tipo_glosa IN {TIPO_GLOSA}", name="ck_glosa_tipo_glosa"),
        CheckConstraint(f"responsabilidade IN {RESPONSABILIDADE_GLOSA}", name="ck_glosa_responsabilidade"),
        CheckConstraint(f"status IN {STATUS_GLOSA}", name="ck_glosa_status"),
        CheckConstraint("valor_apresentado_centavos >= 0", name="ck_glosa_apresentado_nao_negativo"),
        CheckConstraint("valor_aprovado_centavos >= 0", name="ck_glosa_aprovado_nao_negativo"),
        CheckConstraint("valor_glosado_centavos >= 0", name="ck_glosa_glosado_nao_negativo"),
        Index("ix_faturamento_glosa_guia_id", "guia_id"),
        Index("ix_faturamento_glosa_item_guia_id", "item_guia_id"),
        Index("ix_faturamento_glosa_lote_id", "lote_id"),
        Index("ix_faturamento_glosa_status", "status"),
        Index("ix_faturamento_glosa_codigo_motivo", "codigo_motivo"),
        Index("ix_faturamento_glosa_data_recebimento", "data_recebimento"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True
    )
    guia_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_guia.id", ondelete="CASCADE")
    )
    item_guia_id: Mapped[int | None] = mapped_column(
        ForeignKey("faturamento_item_guia.id", ondelete="CASCADE"), nullable=True
    )
    lote_id: Mapped[int | None] = mapped_column(
        ForeignKey("faturamento_lote.id", ondelete="CASCADE"), nullable=True
    )
    tipo_glosa: Mapped[str] = mapped_column(String(10))
    valor_apresentado_centavos: Mapped[int] = mapped_column(Integer)
    valor_aprovado_centavos: Mapped[int] = mapped_column(Integer, default=0)
    valor_glosado_centavos: Mapped[int] = mapped_column(Integer)
    codigo_motivo: Mapped[str] = mapped_column(String(20))
    descricao_motivo: Mapped[str] = mapped_column(String(200))
    responsabilidade: Mapped[str] = mapped_column(String(10), default="externa")
    responsavel_analise_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    data_recebimento: Mapped[date] = mapped_column(Date)
    prazo_contestacao: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="recebida")
    decisao: Mapped[str | None] = mapped_column(String(200), nullable=True)
    observacoes: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    unidade = relationship("Unidade", lazy="joined")
    guia = relationship("Guia", lazy="joined")
    item_guia = relationship("ItemGuia", lazy="joined")
    lote = relationship("Lote", lazy="joined")
    responsavel_analise = relationship("Usuario", lazy="joined")
    recursos: Mapped[list["Recurso"]] = relationship(
        back_populates="glosa", cascade="all, delete-orphan", lazy="selectin"
    )


# ============================================================================
# Recursos de glosa
# ============================================================================

class Recurso(Base):
    """Recurso de glosa, com fundamentação e documentos comprobatórios."""

    __tablename__ = "faturamento_recurso"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUS_RECURSO}", name="ck_recurso_status"),
        CheckConstraint("valor_solicitado_centavos >= 0", name="ck_recurso_solicitado_nao_negativo"),
        CheckConstraint("valor_recuperado_centavos >= 0", name="ck_recurso_recuperado_nao_negativo"),
        CheckConstraint("saldo_glosado_centavos >= 0", name="ck_recurso_saldo_nao_negativo"),
        Index("ix_faturamento_recurso_glosa_id", "glosa_id"),
        Index("ix_faturamento_recurso_guia_id", "guia_id"),
        Index("ix_faturamento_recurso_lote_id", "lote_id"),
        Index("ix_faturamento_recurso_protocolo", "protocolo"),
        Index("ix_faturamento_recurso_status", "status"),
        Index("ix_faturamento_recurso_data_envio", "data_envio"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True
    )
    glosa_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_glosa.id", ondelete="CASCADE")
    )
    guia_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_guia.id", ondelete="CASCADE")
    )
    lote_id: Mapped[int | None] = mapped_column(
        ForeignKey("faturamento_lote.id", ondelete="CASCADE"), nullable=True
    )
    protocolo: Mapped[str | None] = mapped_column(String(100), nullable=True)
    destinatario: Mapped[str | None] = mapped_column(String(150), nullable=True)
    data_envio: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fundamentacao: Mapped[str | None] = mapped_column(Text, nullable=True)
    valor_solicitado_centavos: Mapped[int] = mapped_column(Integer, default=0)
    valor_recuperado_centavos: Mapped[int] = mapped_column(Integer, default=0)
    saldo_glosado_centavos: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="preparado")
    decisao: Mapped[str | None] = mapped_column(String(200), nullable=True)
    data_decisao: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    responsavel_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    unidade = relationship("Unidade", lazy="joined")
    glosa = relationship("Glosa", lazy="joined")
    guia = relationship("Guia", lazy="joined")
    lote = relationship("Lote", lazy="joined")
    responsavel = relationship("Usuario", lazy="joined")
    anexos: Mapped[list["RecursoAnexo"]] = relationship(
        back_populates="recurso", cascade="all, delete-orphan", lazy="selectin"
    )


class RecursoAnexo(Base):
    """Documento comprobatório anexado a um recurso."""

    __tablename__ = "faturamento_recurso_anexo"
    __table_args__ = (
        Index("ix_faturamento_recurso_anexo_recurso_id", "recurso_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    recurso_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_recurso.id", ondelete="CASCADE")
    )
    nome_arquivo: Mapped[str] = mapped_column(String(200))
    caminho_arquivo: Mapped[str] = mapped_column(String(500))
    hash_arquivo: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tipo_mime: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tamanho_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    recurso: Mapped[Recurso] = relationship(back_populates="anexos")


# ============================================================================
# Conciliação financeira
# ============================================================================

class Recebimento(Base):
    """Recebimento financeiro vinculado a um lote (conciliação)."""

    __tablename__ = "faturamento_recebimento"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUS_RECEBIMENTO}", name="ck_recebimento_status"),
        CheckConstraint("valor_recebido_centavos >= 0", name="ck_recebimento_valor_nao_negativo"),
        CheckConstraint("diferenca_centavos IS NULL OR diferenca_centavos IS NOT NULL", name="ck_recebimento_diferenca"),
        Index("ix_faturamento_recebimento_lote_id", "lote_id"),
        Index("ix_faturamento_recebimento_status", "status"),
        Index("ix_faturamento_recebimento_data_recebimento", "data_recebimento"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(
        ForeignKey("faturamento_lote.id", ondelete="CASCADE")
    )
    demonstrativo_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    valor_recebido_centavos: Mapped[int] = mapped_column(Integer)
    data_recebimento: Mapped[date] = mapped_column(Date)
    data_prevista: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pendente")
    diferenca_centavos: Mapped[int | None] = mapped_column(Integer, nullable=True)
    observacoes: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    lote: Mapped[Lote] = relationship(back_populates="recebimentos")


# ============================================================================
# Histórico de importação de arquivos TISS / retornos
# ============================================================================

class ImportacaoHistorico(Base):
    """Registro de processamento de arquivos TISS, retornos e demonstrativos."""

    __tablename__ = "faturamento_importacao_historico"
    __table_args__ = (
        CheckConstraint(f"status IN {STATUS_IMPORTACAO}", name="ck_importacao_status"),
        CheckConstraint(f"tipo_arquivo IN {TIPO_ARQUIVO_IMPORTACAO}", name="ck_importacao_tipo_arquivo"),
        Index("ix_faturamento_importacao_historico_tipo_arquivo", "tipo_arquivo"),
        Index("ix_faturamento_importacao_historico_status", "status"),
        Index("ix_faturamento_importacao_historico_protocolo", "protocolo"),
        Index("ix_faturamento_importacao_historico_hash", "hash_arquivo"),
        Index("ix_faturamento_importacao_historico_processado_em", "processado_em"),
        Index("ix_faturamento_importacao_historico_usuario_id", "usuario_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unidade_id: Mapped[int | None] = mapped_column(
        ForeignKey("unidades.id", ondelete="CASCADE"), nullable=True
    )
    tipo_arquivo: Mapped[str] = mapped_column(String(30))
    nome_arquivo: Mapped[str] = mapped_column(String(200))
    hash_arquivo: Mapped[str | None] = mapped_column(String(128), nullable=True)
    versao_layout: Mapped[str | None] = mapped_column(String(20), nullable=True)
    protocolo: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="processado")
    registros_processados: Mapped[int] = mapped_column(Integer, default=0)
    registros_rejeitados: Mapped[int] = mapped_column(Integer, default=0)
    erros: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    processado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )

    unidade = relationship("Unidade", lazy="joined")
    usuario = relationship("Usuario", lazy="joined")

