"""Schemas Pydantic da Central de Integrações e Automações."""

from datetime import datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Utilitários
# ---------------------------------------------------------------------------

def novo_chave_idempotencia() -> str:
    return uuid4().hex


# ---------------------------------------------------------------------------
# Tokens de API
# ---------------------------------------------------------------------------

class EscopoOut(BaseModel):
    codigo: str
    descricao: str
    recurso: str
    acao: str


class TokenAPICreate(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    finalidade: str = Field(min_length=1, max_length=120)
    escopos: list[str] = Field(default_factory=list)
    expira_em: datetime | None = None
    unidade_id: int | None = None


class TokenAPIOut(BaseModel):
    """Retornada na listagem: NUNCA expõe o token puro nem o hash."""
    id: int
    nome: str
    finalidade: str
    escopos: list[str]
    expira_em: datetime | None
    revogado_em: datetime | None
    ultimo_uso_em: datetime | None
    ativo: bool
    unidade_id: int | None
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenAPICriadoOut(TokenAPIOut):
    """Retornada somente no momento da criação: expõe o token puro uma única vez."""
    token: str


class TokenAPIRevogarOut(BaseModel):
    id: int
    revogado_em: datetime


# ---------------------------------------------------------------------------
# Webhooks
# ---------------------------------------------------------------------------

class WebhookCreate(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    descricao: str | None = None
    url: str
    eventos: list[str] = Field(default_factory=list)
    unidade_id: int | None = None


class WebhookUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=1, max_length=120)
    descricao: str | None = None
    url: str | None = None
    eventos: list[str] | None = None
    ativo: bool | None = None


class WebhookOut(BaseModel):
    id: int
    nome: str
    descricao: str | None
    url: str
    eventos: list[str]
    ativo: bool
    unidade_id: int | None
    ultimo_envio_em: datetime | None
    criado_em: datetime
    atualizado_em: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Eventos de saída (outbox)
# ---------------------------------------------------------------------------

class EventoSaidaOut(BaseModel):
    id: int
    nome_evento: str
    versao_contrato: str
    ocorrido_em: datetime
    unidade_id: int | None
    entidade_origem_id: int | None
    tipo_entidade_origem: str | None
    correlacao_id: str | None
    causalidade_id: str | None
    chave_idempotencia: str | None
    dados: dict
    metadados: dict
    situacao: str
    processado_em: datetime | None
    tentativas: int
    erro_tecnico: str | None
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class EventoSaidaFiltro(BaseModel):
    nome_evento: str | None = None
    situacao: str | None = None
    unidade_id: int | None = None
    data_inicio: datetime | None = None
    data_fim: datetime | None = None


# ---------------------------------------------------------------------------
# Entregas de webhook
# ---------------------------------------------------------------------------

class EntregaWebhookOut(BaseModel):
    id: int
    webhook_id: int
    evento_saida_id: int
    status_http: int | None
    resposta_resumo: str | None
    duracao_ms: int | None
    quantidade_tentativas: int
    proxima_tentativa_em: datetime | None
    erro_tecnico: str | None
    situacao: str
    criado_em: datetime
    atualizado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class TentativaEntregaOut(BaseModel):
    id: int
    entrega_id: int
    status_http: int | None
    duracao_ms: int | None
    erro_tecnico: str | None
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Automações
# ---------------------------------------------------------------------------

class CondicaoAutomacaoIn(BaseModel):
    campo: str = Field(min_length=1)
    operador: str = Field(min_length=1)
    valor: Any


class AcaoAutomacaoIn(BaseModel):
    tipo: str = Field(min_length=1)
    parametros: dict[str, Any] = Field(default_factory=dict)


class AutomacaoCreate(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    descricao: str | None = None
    evento_disparador: str = Field(min_length=1)
    unidade_id: int | None = None
    condicoes: list[CondicaoAutomacaoIn] = Field(default_factory=list)
    acoes: list[AcaoAutomacaoIn] = Field(default_factory=list)


class AutomacaoUpdate(BaseModel):
    nome: str | None = Field(default=None, min_length=1, max_length=120)
    descricao: str | None = None
    evento_disparador: str | None = Field(default=None, min_length=1)
    ativo: bool | None = None
    condicoes: list[CondicaoAutomacaoIn] | None = None
    acoes: list[AcaoAutomacaoIn] | None = None


class AutomacaoOut(BaseModel):
    id: int
    nome: str
    descricao: str | None
    evento_disparador: str
    ativo: bool
    unidade_id: int | None
    criado_em: datetime
    atualizado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class AutomacaoDetalheOut(AutomacaoOut):
    condicoes: list[CondicaoAutomacaoIn] = Field(default_factory=list)
    acoes: list[AcaoAutomacaoIn] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Execuções de automação
# ---------------------------------------------------------------------------

class ExecucaoAutomacaoOut(BaseModel):
    id: int
    automacao_id: int
    evento_saida_id: int | None
    inicio_em: datetime
    fim_em: datetime | None
    situacao: str
    condicoes_avaliadas: list[dict]
    acoes_executadas: list[dict]
    resultados: dict
    erros: list[dict]
    tentativas: int
    duracao_ms: int | None
    correlacao_id: str | None

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class IndicadorDashboard(BaseModel):
    quantidade_integracoes: int = 0
    integracaoes_ativas: int = 0
    integracaoes_inativas: int = 0
    webhooks: int = 0
    webhooks_ativos: int = 0
    eventos_processados: int = 0
    eventos_pendentes: int = 0
    eventos_falhados: int = 0
    entregas_bem_sucedidas: int = 0
    entregas_falhadas: int = 0
    automacoes_ativas: int = 0
    execucoes_automacoes: int = 0
    tarefas_pendentes: int = 0
    tarefas_processando: int = 0
    tarefas_falhadas: int = 0
    erros_recentes: int = 0


# ---------------------------------------------------------------------------
# API externa versionada (respostas padronizadas)
# ---------------------------------------------------------------------------

class RespostaPagina(BaseModel):
    itens: list[dict[str, Any]]
    total: int
    pagina: int
    paginas: int


class ErroResposta(BaseModel):
    detail: str


class ChaveIdempotenciaIn(BaseModel):
    chave_idempotencia: str = Field(min_length=1)
