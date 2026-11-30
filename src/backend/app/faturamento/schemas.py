"""Schemas Pydantic do módulo de faturamento de convênios (TISS)."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


# ============================================================================
# Tabelas de honorários
# ============================================================================

class ItemHonorarioIn(BaseModel):
    codigo_tuss: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=1, max_length=200)
    valor_centavos: int = Field(ge=0)
    quantidade_maxima: int | None = Field(default=None, ge=1)
    limite_periodo_dias: int | None = Field(default=None, ge=1)
    aplica_plano: bool = True
    aplica_profissional: bool = False
    aplica_unidade: bool = False
    aplica_especialidade: bool = False


class ItemHonorarioEdicao(BaseModel):
    descricao: str | None = Field(default=None, min_length=1, max_length=200)
    valor_centavos: int | None = Field(default=None, ge=0)
    quantidade_maxima: int | None = Field(default=None, ge=1)
    limite_periodo_dias: int | None = Field(default=None, ge=1)
    aplica_plano: bool | None = None
    aplica_profissional: bool | None = None
    aplica_unidade: bool | None = None
    aplica_especialidade: bool | None = None
    ativo: bool | None = None


class ItemHonorarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tabela_honorario_id: int
    codigo_tuss: str
    descricao: str
    valor_centavos: int
    quantidade_maxima: int | None
    limite_periodo_dias: int | None
    aplica_plano: bool
    aplica_profissional: bool
    aplica_unidade: bool
    aplica_especialidade: bool
    ativo: bool


class TabelaHonorarioIn(BaseModel):
    unidade_id: int | None = None
    convenio_id: int
    plano_id: int
    nome: str = Field(min_length=1, max_length=150)
    versao: str = Field(min_length=1, max_length=30)
    vigencia_inicial: date
    vigencia_final: date | None = None
    ativo: bool = True
    itens: list[ItemHonorarioIn] = Field(default_factory=list)


class TabelaHonorarioEdicao(BaseModel):
    unidade_id: int | None = None
    nome: str | None = Field(default=None, min_length=1, max_length=150)
    versao: str | None = Field(default=None, min_length=1, max_length=30)
    vigencia_inicial: date | None = None
    vigencia_final: date | None = None
    ativo: bool | None = None


class TabelaHonorarioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int | None
    convenio_id: int
    plano_id: int
    nome: str
    versao: str
    vigencia_inicial: date
    vigencia_final: date | None
    ativo: bool
    criado_em: datetime
    atualizado_em: datetime
    itens: list[ItemHonorarioOut] = []


# ============================================================================
# Catálogo TUSS
# ============================================================================

class CatalogoTUSSOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo_tuss: str
    descricao: str
    grupo: str | None
    subgrupo: str | None
    versao_origem: str
    vigencia_inicial: date | None
    vigencia_final: date | None
    status: str
    criado_em: datetime


# ============================================================================
# Autorizações
# ============================================================================

class ItemAutorizacaoIn(BaseModel):
    codigo_tuss: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=1, max_length=200)
    quantidade: int = Field(ge=1)
    valor_solicitado_centavos: int = Field(ge=0)


class ItemAutorizacaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    autorizacao_id: int
    codigo_tuss: str
    descricao: str
    quantidade: int
    valor_solicitado_centavos: int
    status_item: str


class AutorizacaoIn(BaseModel):
    unidade_id: int | None = None
    convenio_id: int
    plano_id: int | None = None
    carteirinha_id: int | None = None
    paciente_id: int
    profissional_solicitante_id: int | None = None
    profissional_executante_id: int | None = None
    consulta_id: int | None = None
    numero_solicitacao: str = Field(min_length=1, max_length=50)
    status: str = "rascunho"
    protocolo: str | None = Field(default=None, max_length=100)
    prazo_resposta: date | None = None
    itens: list[ItemAutorizacaoIn] = Field(default_factory=list)


class AutorizacaoEdicao(BaseModel):
    unidade_id: int | None = None
    convenio_id: int | None = None
    plano_id: int | None = None
    carteirinha_id: int | None = None
    paciente_id: int | None = None
    profissional_solicitante_id: int | None = None
    profissional_executante_id: int | None = None
    consulta_id: int | None = None
    status: str | None = None
    protocolo: str | None = Field(default=None, max_length=100)
    prazo_resposta: date | None = None
    resposta_em: datetime | None = None
    cancelado_em: datetime | None = None
    expirado_em: datetime | None = None


class AutorizacaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int | None
    convenio_id: int
    plano_id: int | None
    carteirinha_id: int | None
    paciente_id: int
    profissional_solicitante_id: int | None
    profissional_executante_id: int | None
    consulta_id: int | None
    numero_solicitacao: str
    status: str
    protocolo: str | None
    prazo_resposta: date | None
    resposta_em: datetime | None
    cancelado_em: datetime | None
    expirado_em: datetime | None
    criado_em: datetime
    atualizado_em: datetime
    itens: list[ItemAutorizacaoOut] = []


# ============================================================================
# Guias
# ============================================================================

class ItemGuiaIn(BaseModel):
    codigo_tuss: str = Field(min_length=1, max_length=20)
    descricao: str = Field(min_length=1, max_length=200)
    versao_tabela: str | None = Field(default=None, max_length=30)
    quantidade: int = Field(ge=1)
    valor_unitario_centavos: int = Field(ge=0)
    valor_total_centavos: int = Field(ge=0)
    valor_aprovado_centavos: int | None = Field(default=0, ge=0)
    valor_glosado_centavos: int | None = Field(default=0, ge=0)


class ItemGuiaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    guia_id: int
    codigo_tuss: str
    descricao: str
    versao_tabela: str | None
    quantidade: int
    valor_unitario_centavos: int
    valor_total_centavos: int
    valor_aprovado_centavos: int
    valor_glosado_centavos: int


class GuiaIn(BaseModel):
    unidade_id: int | None = None
    convenio_id: int
    plano_id: int | None = None
    carteirinha_id: int | None = None
    paciente_id: int
    profissional_solicitante_id: int | None = None
    profissional_executante_id: int | None = None
    consulta_id: int | None = None
    autorizacao_id: int | None = None
    numero_guia: str = Field(min_length=1, max_length=50)
    tipo_guia: str
    data_atendimento: date
    data_emissao: date
    itens: list[ItemGuiaIn] = Field(default_factory=list)


class GuiaEdicao(BaseModel):
    unidade_id: int | None = None
    convenio_id: int | None = None
    plano_id: int | None = None
    carteirinha_id: int | None = None
    paciente_id: int | None = None
    profissional_solicitante_id: int | None = None
    profissional_executante_id: int | None = None
    consulta_id: int | None = None
    autorizacao_id: int | None = None
    numero_guia: str | None = Field(default=None, min_length=1, max_length=50)
    tipo_guia: str | None = None
    data_atendimento: date | None = None
    data_emissao: date | None = None
    situacao: str | None = None
    valor_bruto_centavos: int | None = Field(default=None, ge=0)
    valor_aprovado_centavos: int | None = Field(default=None, ge=0)
    valor_glosado_centavos: int | None = Field(default=None, ge=0)
    cancelado_em: datetime | None = None
    cancelado_por_id: int | None = None
    motivo_cancelamento: str | None = Field(default=None, max_length=2000)


class GuiaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int | None
    convenio_id: int
    plano_id: int | None
    carteirinha_id: int | None
    paciente_id: int
    profissional_solicitante_id: int | None
    profissional_executante_id: int | None
    consulta_id: int | None
    autorizacao_id: int | None
    numero_guia: str
    tipo_guia: str
    data_atendimento: date
    data_emissao: date
    situacao: str
    valor_bruto_centavos: int
    valor_aprovado_centavos: int
    valor_glosado_centavos: int
    cancelado_em: datetime | None
    cancelado_por_id: int | None
    motivo_cancelamento: str | None
    criado_em: datetime
    atualizado_em: datetime
    itens: list[ItemGuiaOut] = []
    lotes: list[int] = []


# ============================================================================
# Lotes
# ============================================================================

class GuiaLoteIn(BaseModel):
    guia_id: int


class GuiaLoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lote_id: int
    guia_id: int


class LoteIn(BaseModel):
    convenio_id: int
    unidade_id: int | None = None
    numero_lote: str = Field(min_length=1, max_length=50)
    competencia: str = Field(min_length=7, max_length=7)  # YYYY-MM
    status: str = "aberto"
    tiss_versao: str | None = Field(default=None, max_length=20)
    arquivo_transmissao: str | None = Field(default=None, max_length=500)
    hash_arquivo: str | None = Field(default=None, max_length=128)
    protocolo_envio: str | None = Field(default=None, max_length=100)


class LoteEdicao(BaseModel):
    convenio_id: int | None = None
    unidade_id: int | None = None
    numero_lote: str | None = Field(default=None, min_length=1, max_length=50)
    competencia: str | None = Field(default=None, min_length=7, max_length=7)
    status: str | None = None
    tiss_versao: str | None = Field(default=None, max_length=20)
    arquivo_transmissao: str | None = Field(default=None, max_length=500)
    hash_arquivo: str | None = Field(default=None, max_length=128)
    protocolo_envio: str | None = Field(default=None, max_length=100)
    data_envio: datetime | None = None
    data_retorno: datetime | None = None
    aceite_em: datetime | None = None
    rejeicao_motivo: str | None = Field(default=None, max_length=2000)
    fechado_em: datetime | None = None
    reaberto_em: datetime | None = None


class LoteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    convenio_id: int
    unidade_id: int | None
    numero_lote: str
    competencia: str
    status: str
    total_guias: int
    total_itens: int
    valor_bruto_centavos: int
    valor_aprovado_centavos: int
    valor_glosado_centavos: int
    tiss_versao: str | None
    arquivo_transmissao: str | None
    hash_arquivo: str | None
    protocolo_envio: str | None
    data_envio: datetime | None
    data_retorno: datetime | None
    aceite_em: datetime | None
    rejeicao_motivo: str | None
    fechado_em: datetime | None
    reaberto_em: datetime | None
    criado_em: datetime
    atualizado_em: datetime
    guias: list[GuiaLoteOut] = []


# ============================================================================
# Glosas
# ============================================================================

class GlosaIn(BaseModel):
    guia_id: int
    item_guia_id: int | None = None
    lote_id: int | None = None
    tipo_glosa: str
    valor_apresentado_centavos: int = Field(ge=0)
    valor_aprovado_centavos: int | None = Field(default=0, ge=0)
    valor_glosado_centavos: int = Field(ge=0)
    codigo_motivo: str = Field(min_length=1, max_length=20)
    descricao_motivo: str = Field(min_length=1, max_length=200)
    responsabilidade: str = "externa"
    responsavel_analise_id: int | None = None
    data_recebimento: date
    prazo_contestacao: date | None = None
    status: str = "recebida"
    decisao: str | None = Field(default=None, max_length=200)
    observacoes: str | None = Field(default=None, max_length=2000)


class GlosaEdicao(BaseModel):
    guia_id: int | None = None
    item_guia_id: int | None = None
    lote_id: int | None = None
    tipo_glosa: str | None = None
    valor_apresentado_centavos: int | None = Field(default=None, ge=0)
    valor_aprovado_centavos: int | None = Field(default=None, ge=0)
    valor_glosado_centavos: int | None = Field(default=None, ge=0)
    codigo_motivo: str | None = Field(default=None, min_length=1, max_length=20)
    descricao_motivo: str | None = Field(default=None, min_length=1, max_length=200)
    responsabilidade: str | None = None
    responsavel_analise_id: int | None = None
    data_recebimento: date | None = None
    prazo_contestacao: date | None = None
    status: str | None = None
    decisao: str | None = Field(default=None, max_length=200)
    observacoes: str | None = Field(default=None, max_length=2000)


class GlosaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int | None
    guia_id: int
    item_guia_id: int | None
    lote_id: int | None
    tipo_glosa: str
    valor_apresentado_centavos: int
    valor_aprovado_centavos: int
    valor_glosado_centavos: int
    codigo_motivo: str
    descricao_motivo: str
    responsabilidade: str
    responsavel_analise_id: int | None
    data_recebimento: date
    prazo_contestacao: date | None
    status: str
    decisao: str | None
    observacoes: str | None
    criado_em: datetime
    atualizado_em: datetime


# ============================================================================
# Recursos
# ============================================================================

class RecursoAnexoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recurso_id: int
    nome_arquivo: str
    caminho_arquivo: str
    hash_arquivo: str | None
    tipo_mime: str | None
    tamanho_bytes: int | None
    criado_em: datetime


class RecursoIn(BaseModel):
    guia_id: int
    lote_id: int | None = None
    protocolo: str | None = Field(default=None, max_length=100)
    destinatario: str | None = Field(default=None, max_length=150)
    data_envio: datetime | None = None
    fundamentacao: str | None = Field(default=None, max_length=2000)
    valor_solicitado_centavos: int | None = Field(default=0, ge=0)
    status: str = "preparado"


class RecursoEdicao(BaseModel):
    guia_id: int | None = None
    lote_id: int | None = None
    protocolo: str | None = Field(default=None, max_length=100)
    destinatario: str | None = Field(default=None, max_length=150)
    data_envio: datetime | None = None
    fundamentacao: str | None = Field(default=None, max_length=2000)
    valor_solicitado_centavos: int | None = Field(default=None, ge=0)
    valor_recuperado_centavos: int | None = Field(default=None, ge=0)
    saldo_glosado_centavos: int | None = Field(default=None, ge=0)
    status: str | None = None
    decisao: str | None = Field(default=None, max_length=200)
    data_decisao: datetime | None = None
    responsavel_id: int | None = None


class RecursoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int | None
    glosa_id: int
    guia_id: int
    lote_id: int | None
    protocolo: str | None
    destinatario: str | None
    data_envio: datetime | None
    fundamentacao: str | None
    valor_solicitado_centavos: int
    valor_recuperado_centavos: int
    saldo_glosado_centavos: int
    status: str
    decisao: str | None
    data_decisao: datetime | None
    responsavel_id: int | None
    criado_em: datetime
    atualizado_em: datetime
    anexos: list[RecursoAnexoOut] = []


# ============================================================================
# Recebimentos
# ============================================================================

class RecebimentoIn(BaseModel):
    lote_id: int
    demonstrativo_id: str | None = Field(default=None, max_length=100)
    valor_recebido_centavos: int = Field(ge=0)
    data_recebimento: date
    data_prevista: date | None = None
    status: str = "pendente"
    diferenca_centavos: int | None = Field(default=None)
    observacoes: str | None = Field(default=None, max_length=2000)


class RecebimentoEdicao(BaseModel):
    lote_id: int | None = None
    demonstrativo_id: str | None = Field(default=None, max_length=100)
    valor_recebido_centavos: int | None = Field(default=None, ge=0)
    data_recebimento: date | None = None
    data_prevista: date | None = None
    status: str | None = None
    diferenca_centavos: int | None = None
    observacoes: str | None = Field(default=None, max_length=2000)


class RecebimentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lote_id: int
    demonstrativo_id: str | None
    valor_recebido_centavos: int
    data_recebimento: date
    data_prevista: date | None
    status: str
    diferenca_centavos: int | None
    observacoes: str | None
    criado_em: datetime
    atualizado_em: datetime


# ============================================================================
# Importações
# ============================================================================

class ImportacaoHistoricoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unidade_id: int | None
    tipo_arquivo: str
    nome_arquivo: str
    hash_arquivo: str | None
    versao_layout: str | None
    protocolo: str | None
    status: str
    registros_processados: int
    registros_rejeitados: int
    erros: str | None
    processado_em: datetime
    usuario_id: int | None
