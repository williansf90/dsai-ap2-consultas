from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.paginacao import Pagina


class AvaliacaoIn(BaseModel):
    nota: int = Field(ge=1, le=5)
    comentario: str | None = Field(default=None, max_length=1000)


class AvaliacaoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nota: int
    comentario: str | None
    criado_em: datetime


class AvaliacaoPublica(BaseModel):
    id: int
    nota: int
    comentario: str | None
    criado_em: datetime
    autor: str  # sempre "Paciente verificado" (privacidade do paciente)


class AvaliacaoRecebida(AvaliacaoOut):
    consulta_inicio: datetime


class MinhasAvaliacoes(BaseModel):
    nota_media: float | None
    total_avaliacoes: int
    itens: list[AvaliacaoRecebida]
    total: int
    pagina: int
    paginas: int


PaginaAvaliacoesPublicas = Pagina[AvaliacaoPublica]
