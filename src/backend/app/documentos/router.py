"""Rotas de documentos: envio exclusivo do paciente; leitura do paciente e do profissional
autorizado. Recepção e admin não acessam (403)."""
from fastapi import APIRouter, Depends, File, Form, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.erros import RegraViolada
from app.core.seguranca import exige_perfil
from app.documentos import service
from app.documentos.models import TAMANHO_MAXIMO
from app.documentos.schemas import MAX_TITULO, Categoria, DocumentoOut, DocumentosPagina

router = APIRouter(tags=["documentos"])
paciente = exige_perfil("paciente")
leitura = exige_perfil("paciente", "profissional")


async def _ler_arquivo(arquivo: UploadFile) -> bytes:
    """Lê o upload em blocos e para de ler assim que o limite é ultrapassado."""
    conteudo = bytearray()
    while bloco := await arquivo.read(1024 * 1024):
        conteudo += bloco
        if len(conteudo) > TAMANHO_MAXIMO:
            raise RegraViolada(service.MSG_EXCEDE)
    return bytes(conteudo)


@router.post("/documentos", response_model=DocumentoOut, status_code=status.HTTP_201_CREATED)
async def enviar(
    arquivo: UploadFile = File(...),
    titulo: str = Form(..., min_length=1, max_length=MAX_TITULO),
    categoria: Categoria = Form(...),
    consulta_id: int | None = Form(None),
    usuario=Depends(paciente),
    db: Session = Depends(get_db),
):
    """Envia um documento para o prontuário do próprio paciente (consulta opcional)."""
    conteudo = await _ler_arquivo(arquivo)
    documento = service.enviar(
        db, usuario, arquivo.filename or "", conteudo, titulo, categoria, consulta_id
    )
    return service._para_saida(documento)


@router.get("/documentos/paciente/{paciente_id}", response_model=DocumentosPagina)
def listar(
    paciente_id: int,
    categoria: Categoria | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA_DOCUMENTOS,
    usuario=Depends(leitura),
    db: Session = Depends(get_db),
):
    """Paciente: todos os documentos próprios. Profissional: apenas os autorizados."""
    return service.listar(
        db, usuario, paciente_id, categoria=categoria, pagina=pagina, por_pagina=por_pagina
    )


@router.get("/documentos/{documento_id}/arquivo")
def baixar(
    documento_id: int,
    usuario=Depends(leitura),
    db: Session = Depends(get_db),
):
    """Download do arquivo: paciente só o próprio; profissional só com autorização (auditado)."""
    conteudo, mime, nome = service.arquivo(db, usuario, documento_id)
    return Response(content=conteudo, media_type=mime, headers={"Content-Disposition": service.cabecalho_anexo(nome)})
