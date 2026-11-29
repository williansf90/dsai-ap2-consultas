from datetime import datetime

from pydantic import BaseModel

from app.anamnese.schemas import AnamneseIndicador


class PacienteIdentificacao(BaseModel):
    """Identificação básica do paciente, limitada ao necessário (SPEC RN10)."""

    id: int
    nome: str
    cpf: str | None


class Ref(BaseModel):
    id: int
    nome: str


class ProfissionalRef(Ref):
    registro: str


class AtendimentoItem(BaseModel):
    """Item do histórico; nunca contém a anotação (apenas a autorização para vê-la)."""

    consulta_id: int
    inicio: datetime
    fim: datetime
    status: str
    profissional: ProfissionalRef
    especialidade: Ref
    unidade: Ref
    tipo_consulta: Ref
    anotacao_autorizada: bool
    anamnese: AnamneseIndicador | None = None


class AtendimentoDetalhe(AtendimentoItem):
    anotacao: str | None


class ProntuarioPagina(BaseModel):
    paciente: PacienteIdentificacao
    itens: list[AtendimentoItem]
    total: int
    pagina: int
    paginas: int
