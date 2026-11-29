"""Schemas Pydantic para entrada/saída do módulo termos_consentimento."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

StatusSolicitacao = Literal["pendente", "aceito", "recusado", "expirado"]

NUMERO_VERSAO_MAX = 20
TITULO_MAX = 200
CATEGORIA_MAX = 50
CONTEUDO_MIN = 1
NOME_DECLARADO_MAX = 120


# ---------- gestão de modelos ----------

class TermoConsentimentoCreate(BaseModel):
    categoria: str = Field(min_length=1, max_length=CATEGORIA_MAX)
    unidade_id: int
    numero_versao: str = Field(min_length=1, max_length=NUMERO_VERSAO_MAX)
    titulo: str = Field(min_length=1, max_length=TITULO_MAX)
    conteudo: str = Field(min_length=CONTEUDO_MIN)
    ativo: bool = True


class TermoConsentimentoUpdate(BaseModel):
    categoria: str | None = Field(None, min_length=1, max_length=CATEGORIA_MAX)
    numero_versao: str | None = Field(None, min_length=1, max_length=NUMERO_VERSAO_MAX)
    titulo: str | None = Field(None, min_length=1, max_length=TITULO_MAX)
    conteudo: str | None = Field(None, min_length=CONTEUDO_MIN)
    ativo: bool | None = None


class VersaoTermoConsentimentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    termo_id: int
    numero_versao: str
    titulo: str
    categoria: str
    conteudo: str
    criado_por_id: int
    criado_em: datetime


class TermoConsentimentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    versao_atual_id: int | None
    ativo: bool
    unidade_id: int
    unidade_nome: str | None
    criado_por_id: int
    criado_em: datetime
    atualizado_em: datetime
    versao_atual: VersaoTermoConsentimentoOut | None = None


class TermoConsentimentoList(BaseModel):
    id: int
    numero_versao: str
    titulo: str
    categoria: str
    ativo: bool
    unidade_id: int
    unidade_nome: str | None
    criado_em: datetime


# ---------- disponibilização e solicitação ----------

class SolicitacaoAceiteCreate(BaseModel):
    termo_id: int
    paciente_id: int
    data_expiracao: datetime


class SolicitacaoAceiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    paciente_id: int
    versao_termo_id: int
    status: StatusSolicitacao
    data_expiracao: datetime
    data_resposta: datetime | None
    ip: str | None
    user_agent: str | None
    nome_declarado: str | None
    unidade_id: int
    criado_em: datetime


class SolicitacaoAceiteComTokenOut(SolicitacaoAceiteOut):
    token: str


class SolicitacaoAceiteList(BaseModel):
    id: int
    status: StatusSolicitacao
    categoria: str
    titulo: str
    numero_versao: str
    data_expiracao: datetime
    data_resposta: datetime | None
    criado_em: datetime


# ---------- aceite / recusa via token ----------

class AceiteIn(BaseModel):
    nome_declarado: str = Field(min_length=1, max_length=NOME_DECLARADO_MAX)


class LeituraPublicaOut(BaseModel):
    id: int
    termo_id: int
    versao_termo_id: int
    numero_versao: str
    titulo: str
    categoria: str
    conteudo: str
    data_expiracao: datetime
    status: StatusSolicitacao
