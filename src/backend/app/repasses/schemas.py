"""Schemas de repasses e comissões. Valores sempre em centavos; sem dados de pacientes."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


# ---------- regras ----------


class RegraIn(BaseModel):
    profissional_id: int
    unidade_id: int
    tipo: Literal["percentual", "fixo"]
    percentual: int | None = Field(default=None, ge=1, le=100)
    valor_fixo_centavos: int | None = Field(default=None, gt=0)
    vigencia_inicio: date
    vigencia_fim: date | None = None


class RegraEdicao(BaseModel):
    tipo: Literal["percentual", "fixo"] | None = None
    percentual: int | None = Field(default=None, ge=1, le=100)
    valor_fixo_centavos: int | None = Field(default=None, gt=0)
    vigencia_inicio: date | None = None
    vigencia_fim: date | None = None


class RegraOut(BaseModel):
    id: int
    profissional_id: int
    profissional_nome: str
    unidade_id: int
    unidade_nome: str
    tipo: str
    percentual: int | None
    valor_fixo_centavos: int | None
    vigencia_inicio: date
    vigencia_fim: date | None
    criado_em: datetime
    atualizado_em: datetime | None


# ---------- repasses ----------


class RepasseItem(BaseModel):
    id: int
    consulta_id: int
    consulta_inicio: datetime
    tipo_consulta: str
    forma_pagamento: str
    profissional_id: int
    profissional_nome: str
    unidade_id: int
    unidade_nome: str
    valor_recebido_centavos: int
    valor_repasse_centavos: int
    tipo_aplicado: str
    situacao: str
    criado_em: datetime
    liquidado_em: datetime | None


class RepasseDetalhe(RepasseItem):
    regra_id: int
    percentual_aplicado: int | None
    valor_fixo_aplicado_centavos: int | None
    liquidado_valor_centavos: int | None
    liquidado_por_nome: str | None
    cancelado_em: datetime | None


class ResumoProfissionalRepasse(BaseModel):
    profissional_id: int
    nome: str
    pendente_centavos: int
    liquidado_centavos: int
    cancelado_centavos: int
    quantidade: int
    debitos_pendentes_centavos: int


class AjusteOut(BaseModel):
    id: int
    repasse_id: int
    consulta_id: int
    tipo: str
    valor_centavos: int
    situacao: str
    motivo: str
    profissional_id: int
    profissional_nome: str
    criado_em: datetime
    compensado_em: datetime | None
    compensado_por_nome: str | None


class ExtratoOut(BaseModel):
    pendente_centavos: int
    liquidado_centavos: int
    debitos_pendentes_centavos: int
    quantidade: int
