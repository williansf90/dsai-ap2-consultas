"""Rotas de termos de consentimento: gestão de modelos, disponibilização, aceite/recusa,
histórico do paciente, PEP e PDF. Fase 1: apenas backend."""
from fastapi import APIRouter, Depends, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import Response, JSONResponse
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.erros import NaoAutenticado, NaoEncontrado
from app.core.paginacao import Pagina
from app.core.seguranca import exige_perfil, ler_access_token
from app.core.tempo import agora_utc
from app.auth.models import Usuario
from app.termos_consentimento import service
from app.termos_consentimento.schemas import (
    AceiteIn,
    LeituraPublicaOut,
    SolicitacaoAceiteComTokenOut,
    SolicitacaoAceiteCreate,
    SolicitacaoAceiteList,
    SolicitacaoAceiteOut,
    TermoConsentimentoCreate,
    TermoConsentimentoList,
    TermoConsentimentoUpdate,
)

router = APIRouter(tags=["termos_consentimento"])

gestao = exige_perfil("admin", "recepcao", "profissional")
leitura_pep = exige_perfil("paciente", "profissional")
apenas_paciente = exige_perfil("paciente")
_bearer_opcional = HTTPBearer(auto_error=False)


# ---------- dependência de autenticação opcional (token público) ----------

def _usuario_opcional(
    credenciais=Depends(_bearer_opcional), db: Session = Depends(get_db)
) -> Usuario | None:
    """Usuário autenticado ou None quando não há credenciais (não lança exceção)."""
    if credenciais is None:
        return None
    try:
        dados = ler_access_token(credenciais.credentials)
    except NaoAutenticado:
        return None
    usuario = db.get(Usuario, int(dados["sub"]))
    if usuario is None or not usuario.ativo:
        return None
    return usuario


# ---------- gestão de modelos ----------

@router.post(
    "/termos-consentimento",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
def criar_termo(
    dados: TermoConsentimentoCreate,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Cadastra um modelo de termo e sua primeira versão (201). Audita termo.criar."""
    termo = service.criar_termo(db, usuario, dados)
    return {
        "id": termo.id,
        "versao_atual_id": termo.versao_atual_id,
        "ativo": termo.ativo,
        "unidade_id": termo.unidade_id,
        "criado_por_id": termo.criado_por_id,
        "criado_em": termo.criado_em,
        "atualizado_em": termo.atualizado_em,
    }


@router.get("/termos-consentimento", response_model=Pagina[TermoConsentimentoList])
def listar_termos(
    categoria: str | None = None,
    ativo: bool | None = None,
    unidade_id: int | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA_TERMOS,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Lista modelos com isolamento por unidade (paginado)."""
    return service.listar_termos(
        db, usuario, categoria=categoria, ativo=ativo,
        unidade_id=unidade_id, pagina=pagina, por_pagina=por_pagina,
    )


@router.get("/termos-consentimento/{termo_id}", response_model=dict)
def obter_termo(
    termo_id: int,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Detalhe de um modelo com a versão atual."""
    return service.obter_termo(db, usuario, termo_id)


@router.patch("/termos-consentimento/{termo_id}", response_model=dict)
def editar_termo(
    termo_id: int,
    dados: TermoConsentimentoUpdate,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Edita o modelo: cria nova versão imutável e atualiza versao_atual_id. Audita termo.editar."""
    return service.editar_termo(db, usuario, termo_id, dados)


@router.post("/termos-consentimento/{termo_id}/ativar", response_model=dict)
def ativar_termo(
    termo_id: int,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Ativa o modelo. Audita termo.ativar."""
    return service.ativar_termo(db, usuario, termo_id)


@router.post("/termos-consentimento/{termo_id}/desativar", response_model=dict)
def desativar_termo(
    termo_id: int,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Desativa o modelo. Audita termo.desativar."""
    return service.desativar_termo(db, usuario, termo_id)


# ---------- disponibilização e aceite ----------

@router.post(
    "/termos-consentimento/disponibilizar",
    response_model=SolicitacaoAceiteComTokenOut,
    status_code=status.HTTP_201_CREATED,
)
def disponibilizar(
    dados: SolicitacaoAceiteCreate,
    request: Request,
    usuario=Depends(gestao),
    db: Session = Depends(get_db),
):
    """Disponibiliza um termo a um paciente, gerando token seguro.
    O token é devolvido apenas nesta resposta."""
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    solicitacao, token = service.disponibilizar(db, usuario, dados, ip, user_agent)
    return {
        **SolicitacaoAceiteOut.model_validate(solicitacao).model_dump(),
        "token": token,
    }


@router.get("/termos-consentimento/aceitar/{token}")
def ler_termo_publico(
    token: str,
    db: Session = Depends(get_db),
):
    """Leitura pública do conteúdo da versão preservada via token (sem autenticação).
    Token inválido ou expirado → 404. Resposta não armazenável em cache."""
    resultado = service.ler_termo_publico(db, token)
    if resultado is None:
        raise NaoEncontrado("Link de acesso ao termo não encontrado ou expirado.")
    return JSONResponse(
        content=jsonable_encoder(resultado),
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, private",
            "Pragma": "no-cache",
        },
    )


@router.post("/termos-consentimento/aceitar/{token}", response_model=SolicitacaoAceiteOut)
def aceitar_termo(
    token: str,
    dados: AceiteIn,
    request: Request,
    db: Session = Depends(get_db),
    usuario=Depends(_usuario_opcional),
):
    """Paciente aceita o termo. Atualização atômica.
    Token inválido/expirado/já usado → 404/409."""
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    return service.aceitar(db, token, dados.nome_declarado, ip, user_agent, usuario)


@router.post("/termos-consentimento/recusar/{token}", response_model=SolicitacaoAceiteOut)
def recusar_termo(
    token: str,
    dados: AceiteIn,
    request: Request,
    db: Session = Depends(get_db),
    usuario=Depends(_usuario_opcional),
):
    """Paciente recusa o termo. Mesmo comportamento do aceite, com status = recusado."""
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    return service.recusar(db, token, dados.nome_declarado, ip, user_agent, usuario)


# ---------- paciente: histórico próprio ----------

@router.get("/termos-consentimento/minhas-solicitacoes", response_model=Pagina[SolicitacaoAceiteList])
def minhas_solicitacoes(
    status: str | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA_TERMOS,
    usuario=Depends(apenas_paciente),
    db: Session = Depends(get_db),
):
    """Paciente lista suas próprias solicitações de aceite (paginado, filtro por status)."""
    return service.minhas_solicitacoes(
        db, usuario, status=status, pagina=pagina, por_pagina=por_pagina,
    )


# ---------- PEP ----------

@router.get("/prontuario/pacientes/{paciente_id}/termos", response_model=Pagina[SolicitacaoAceiteList])
def termos_prontuario(
    paciente_id: int,
    status: str | None = None,
    pagina: int = 1,
    por_pagina: int = service.POR_PAGINA_TERMOS,
    usuario=Depends(leitura_pep),
    db: Session = Depends(get_db),
):
    """Termos de consentimento do paciente no contexto do PEP (paciente ou profissional)."""
    return service.termos_prontuario(
        db, usuario, paciente_id, status=status, pagina=pagina, por_pagina=por_pagina,
    )


# ---------- PDF ----------

@router.get("/termos-consentimento/solicitacoes/{solicitacao_id}/pdf")
def gerar_pdf(
    solicitacao_id: int,
    usuario=Depends(leitura_pep),
    db: Session = Depends(get_db),
):
    """Gera e devolve o PDF do termo aceito a partir da versão preservada."""
    pdf_bytes = service.gerar_pdf(db, usuario, solicitacao_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename=termo_consentimento.pdf",
            "Cache-Control": "no-store, no-cache, must-revalidate, private",
            "Pragma": "no-cache",
        },
    )
