"""Schemas da anamnese: questionário de 8 campos, uma linha por versão (SPEC RN1–RN13)."""
from datetime import datetime

from pydantic import BaseModel, Field

# limites por campo (SPEC seção 3)
LIMITES = {
    "queixa_principal": 1000,
    "sintomas": 2000,
    "alergias": 1000,
    "medicamentos": 1000,
    "doencas": 2000,
    "cirurgias": 1000,
    "historico_familiar": 1000,
    "habitos": 2000,
}


class Respostas(BaseModel):
    """Questionário autodeclarado pelo paciente; texto livre em todos os campos."""

    queixa_principal: str = Field("", max_length=LIMITES["queixa_principal"])
    sintomas: str = Field("", max_length=LIMITES["sintomas"])
    alergias: str = Field("", max_length=LIMITES["alergias"])
    medicamentos: str = Field("", max_length=LIMITES["medicamentos"])
    doencas: str = Field("", max_length=LIMITES["doencas"])
    cirurgias: str = Field("", max_length=LIMITES["cirurgias"])
    historico_familiar: str = Field("", max_length=LIMITES["historico_familiar"])
    habitos: str = Field("", max_length=LIMITES["habitos"])


class AnamneseCriarIn(BaseModel):
    consulta_id: int
    respostas: Respostas


class RascunhoIn(BaseModel):
    respostas: Respostas


class Ref(BaseModel):
    id: int
    nome: str


class VersaoOut(BaseModel):
    id: int
    versao: int
    status: str
    respostas: Respostas
    respondido_por: Ref
    criado_em: datetime
    atualizado_em: datetime | None
    submetida_em: datetime | None


class AnamneseOut(BaseModel):
    consulta_id: int
    versao_atual: int
    status: str
    preenchimento: int
    pode_editar: bool
    pode_submeter: bool
    pode_corrigir: bool
    pode_revisar: bool
    revisada_em: datetime | None
    revisada_por: Ref | None
    versoes: list[VersaoOut]


class AnamneseIndicador(BaseModel):
    """Indicador nas listagens: metadados, nunca conteúdo de respostas."""

    status: str
    versao: int
    preenchimento: int
    revisada: bool
