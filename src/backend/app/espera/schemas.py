from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agendamento.schemas import ConsultaOut
from app.core.paginacao import Pagina


class Ref(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class TipoRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class EspecialidadeOpcao(BaseModel):
    id: int
    nome: str
    tipos: list[TipoRef]


class OpcoesEspera(BaseModel):
    especialidades: list[EspecialidadeOpcao]
    unidades: list[Ref]


class InscricaoIn(BaseModel):
    especialidade_id: int
    tipo_consulta_id: int | None = None
    profissional_id: int | None = None
    unidade_id: int | None = None
    data_inicio: date
    data_fim: date
    periodo: Literal["manha", "tarde", "noite"] | None = None


class InscricaoOut(BaseModel):
    id: int
    especialidade: Ref
    tipo_consulta: TipoRef | None
    profissional: Ref | None
    unidade: Ref | None
    data_inicio: date
    data_fim: date
    periodo: str | None
    status: str
    criado_em: datetime


class InscricaoPainel(InscricaoOut):
    paciente: Ref


class OfertaOut(BaseModel):
    id: int
    status: str
    inicio: datetime
    fim: datetime
    expira_em: datetime
    respondida_em: datetime | None
    criado_em: datetime
    profissional: Ref
    unidade: Ref
    tipo_consulta: TipoRef
    especialidade: Ref
    inscricao_id: int


class PaginaOfertas(BaseModel):
    itens: list[OfertaOut]
    total: int
    pagina: int
    paginas: int


PaginaInscricoesPainel = Pagina[InscricaoPainel]
