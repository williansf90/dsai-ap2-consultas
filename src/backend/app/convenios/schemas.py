from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class ConvenioIn(BaseModel):
    nome: str
    codigo_ans: str


class ConvenioEdicao(BaseModel):
    nome: str | None = None
    codigo_ans: str | None = None
    ativo: bool | None = None


class PlanoIn(BaseModel):
    nome: str


class PlanoEdicao(BaseModel):
    nome: str | None = None
    ativo: bool | None = None


class PlanoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    convenio_id: int
    nome: str
    ativo: bool


class ConvenioResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    codigo_ans: str
    ativo: bool


class RefOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class ConvenioOut(ConvenioResumo):
    planos: list[PlanoOut]
    unidades: list[RefOut]
    profissionais: list[RefOut]


class CarteirinhaIn(BaseModel):
    convenio_id: int
    plano_id: int
    numero: str = Field(min_length=1, max_length=30)
    validade: date


class AssociarUnidadeIn(BaseModel):
    unidade_id: int


class AssociarProfissionalIn(BaseModel):
    profissional_id: int


class CarteirinhaEdicao(BaseModel):
    numero: str | None = Field(default=None, min_length=1, max_length=30)
    validade: date | None = None
    ativa: bool | None = None


class CarteirinhaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    convenio: ConvenioResumo
    plano: PlanoOut
    numero: str
    validade: date
    ativa: bool


class PagamentoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    forma: str
    status: str
    valor_centavos: int
    codigo_pix: str | None


class PendenteOut(BaseModel):
    pagamento_id: int
    consulta_id: int
    forma: str
    valor_centavos: int
    codigo_pix: str | None
    paciente: str
    inicio: datetime


class CaixaOut(BaseModel):
    totais: dict[str, int]
    pendentes: list[PendenteOut]
