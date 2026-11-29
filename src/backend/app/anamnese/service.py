"""Anamnese digital pré-consulta: rascunho, submissão imutável, correção por versões,
revisão pelo profissional responsável e auditoria sem conteúdo clínico.

SPEC/2026-11-29-anamnese-pre-consulta.md — o paciente é identificado exclusivamente pela
sessão (nunca por parâmetro); respostas submetidas nunca são alteradas; o profissional vê
somente versões submetidas, sob a política de visibilidade do prontuário
(`anotacao_autorizada`), e a revisão é exclusiva do responsável pela consulta.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agendamento.models import Consulta
from app.agendamento.service import obter_para_transicao
from app.anamnese.models import Anamnese
from app.anamnese.schemas import LIMITES, AnamneseCriarIn, Respostas
from app.atendimento.service import anotacao_autorizada
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.core.erros import Conflito, NaoEncontrado, Proibido, RegraViolada
from app.core.tempo import agora_utc

CAMPOS = tuple(LIMITES)
STATUS_ESCRITA = ("marcada", "confirmada")
MSG_CANCELADA = "A consulta foi cancelada e não pode receber anamnese."
MSG_FORA_DA_JANELA = "A anamnese só pode ser preenchida antes do atendimento."


def preenchimento(respostas: dict) -> int:
    """Percentual de campos com conteúdo (SPEC seção 3), de 0 a 100."""
    preenchidos = sum(1 for campo in CAMPOS if str(respostas.get(campo, "")).strip())
    return preenchidos * 100 // len(CAMPOS)


def _limpar(respostas: Respostas) -> dict:
    """Dump do questionário com textos normalizados (strip)."""
    return {campo: getattr(respostas, campo).strip() for campo in CAMPOS}


def _atual(db: Session, consulta_id: int) -> Anamnese | None:
    """Versão atual (maior `versao`) da consulta."""
    return db.scalar(
        select(Anamnese).where(Anamnese.consulta_id == consulta_id)
        .order_by(Anamnese.versao.desc()).limit(1)
    )


def _validar_janela(consulta: Consulta) -> None:
    """RN3: escritas apenas com a consulta marcada/confirmada; cancelada tem mensagem própria."""
    if consulta.status in ("cancelada_paciente", "cancelada_clinica"):
        raise RegraViolada(MSG_CANCELADA)
    if consulta.status not in STATUS_ESCRITA:
        raise RegraViolada(MSG_FORA_DA_JANELA)


def _para_escrita(db: Session, anamnese_id: int, paciente: Usuario) -> tuple[Anamnese, Consulta]:
    """Anamnese da consulta própria com lock na linha da consulta: serializa escritas
    contra cancelamento/atendimento e valida a janela (RN3). Ordem única de locks:
    leitura simples da anamnese, depois o lock da consulta."""
    anamnese = db.get(Anamnese, anamnese_id)
    if anamnese is None:
        raise NaoEncontrado("Anamnese não encontrada.")
    consulta = obter_para_transicao(db, anamnese.consulta_id)
    if consulta.paciente_id != paciente.id:
        raise NaoEncontrado("Anamnese não encontrada.")
    _validar_janela(consulta)
    return anamnese, consulta


def _auditar(db: Session, acao: str, consulta: Consulta, anamnese: Anamnese, usuario: Usuario) -> None:
    """RN13: identificadores e versão, nunca conteúdo das respostas."""
    registrar_auditoria(
        db, acao=acao, entidade="anamnese", entidade_id=anamnese.id,
        unidade_id=consulta.unidade_id, usuario=usuario,
        detalhes={"consulta_id": consulta.id, "paciente_id": consulta.paciente_id,
                  "profissional_id": consulta.profissional_id, "versao": anamnese.versao},
    )


# ---------- paciente ----------

def criar(db: Session, paciente: Usuario, dados: AnamneseCriarIn) -> Anamnese:
    """RN1/RN2/RN3: cria o rascunho da consulta própria, sob o lock da linha da consulta."""
    consulta = obter_para_transicao(db, dados.consulta_id)
    if consulta.paciente_id != paciente.id:
        raise NaoEncontrado("Consulta não encontrada.")
    _validar_janela(consulta)
    if _atual(db, consulta.id) is not None:
        raise Conflito("Esta consulta já tem uma anamnese.")
    anamnese = Anamnese(
        consulta_id=consulta.id, versao=1, status="rascunho",
        respostas=_limpar(dados.respostas), respondido_por_id=paciente.id,
    )
    db.add(anamnese)
    db.flush()
    _auditar(db, "anamnese.criar", consulta, anamnese, paciente)
    db.commit()
    return anamnese


def editar_rascunho(db: Session, paciente: Usuario, anamnese_id: int, respostas: Respostas) -> Anamnese:
    """RN4: só rascunho do próprio paciente, dentro da janela; não audita (edição de rascunho)."""
    anamnese, _ = _para_escrita(db, anamnese_id, paciente)
    if anamnese.status != "rascunho":
        raise RegraViolada("Somente rascunhos podem ser editados. Corrija por uma nova versão.")
    anamnese.respostas = _limpar(respostas)
    anamnese.atualizado_em = agora_utc()
    db.commit()
    return anamnese


def submeter(db: Session, paciente: Usuario, anamnese_id: int) -> Anamnese:
    """RN5: congela o rascunho; exige queixa principal não vazia."""
    anamnese, consulta = _para_escrita(db, anamnese_id, paciente)
    if anamnese.status != "rascunho":
        raise RegraViolada("Esta versão já foi submetida.")
    if not anamnese.respostas.get("queixa_principal", "").strip():
        raise RegraViolada("Informe a queixa principal antes de submeter.")
    anamnese.status = "submetida"
    anamnese.submetida_em = agora_utc()
    anamnese.atualizado_em = agora_utc()
    db.flush()
    _auditar(db, "anamnese.submeter", consulta, anamnese, paciente)
    db.commit()
    return anamnese


def nova_versao(db: Session, paciente: Usuario, anamnese_id: int) -> Anamnese:
    """RN6: correção da versão submetida mais recente → novo rascunho com cópia das respostas."""
    atual, consulta = _para_escrita(db, anamnese_id, paciente)
    cabeca = _atual(db, consulta.id)
    if atual.id != cabeca.id or atual.status != "submetida":
        raise RegraViolada("Só a versão submetida mais recente pode ser corrigida.")
    nova = Anamnese(
        consulta_id=consulta.id, versao=atual.versao + 1, status="rascunho",
        respostas=dict(atual.respostas), respondido_por_id=paciente.id,
    )
    db.add(nova)
    db.flush()
    _auditar(db, "anamnese.corrigir", consulta, nova, paciente)
    db.commit()
    return nova


# ---------- profissional ----------

def revisar(db: Session, profissional: Usuario, anamnese_id: int) -> Anamnese:
    """RN8: só o responsável pela consulta revisa a versão submetida mais recente."""
    anamnese = db.get(Anamnese, anamnese_id)
    if anamnese is None:
        raise NaoEncontrado("Anamnese não encontrada.")
    consulta = obter_para_transicao(db, anamnese.consulta_id)
    if consulta.profissional.usuario_id != profissional.id:
        raise Proibido("Somente o profissional desta consulta pode revisar a anamnese.")
    cabeca = _atual(db, consulta.id)
    if anamnese.id != cabeca.id or anamnese.status != "submetida":
        raise RegraViolada("Só a versão submetida mais recente pode ser revisada.")
    if anamnese.revisada_em is not None:
        raise RegraViolada("Esta versão já foi revisada.")
    anamnese.revisada_em = agora_utc()
    anamnese.revisada_por_id = profissional.id
    db.flush()
    _auditar(db, "anamnese.revisar", consulta, anamnese, profissional)
    db.commit()
    return anamnese


# ---------- leitura ----------

def _para_versao(versao: Anamnese) -> dict:
    return {
        "id": versao.id,
        "versao": versao.versao,
        "status": versao.status,
        "respostas": versao.respostas,
        "respondido_por": {"id": versao.respondido_por.id, "nome": versao.respondido_por.nome},
        "criado_em": versao.criado_em,
        "atualizado_em": versao.atualizado_em,
        "submetida_em": versao.submetida_em,
    }


def obter(db: Session, usuario: Usuario, consulta_id: int) -> dict:
    """RN1/RN10/RN11: paciente vê só a própria (todas as versões); profissional autorizado
    vê somente versões submetidas e o acesso é auditado; sem versão submetida → 404."""
    consulta = db.get(Consulta, consulta_id)
    if consulta is None:
        raise NaoEncontrado("Anamnese não encontrada.")
    if usuario.perfil == "paciente":
        if consulta.paciente_id != usuario.id:
            raise NaoEncontrado("Anamnese não encontrada.")
    elif usuario.perfil == "profissional":
        if not anotacao_autorizada(db, consulta, usuario):
            raise Proibido("Você não tem acesso à anamnese desta consulta.")
    else:
        raise Proibido("Seu perfil não tem permissão para esta ação.")
    versoes = list(db.scalars(
        select(Anamnese).where(Anamnese.consulta_id == consulta.id).order_by(Anamnese.versao)
    ))
    if usuario.perfil == "profissional":
        versoes = [v for v in versoes if v.status == "submetida"]
        if not versoes:
            raise NaoEncontrado("Anamnese não encontrada.")
        cabeca = versoes[-1]
        _auditar(db, "anamnese.consultar", consulta, cabeca, usuario)
        db.commit()
    else:
        cabeca = versoes[-1] if versoes else None
        if cabeca is None:
            raise NaoEncontrado("Anamnese não encontrada.")
    dentro_da_janela = consulta.status in STATUS_ESCRITA
    responsavel = consulta.profissional.usuario_id == usuario.id
    return {
        "consulta_id": consulta.id,
        "versao_atual": cabeca.versao,
        "status": cabeca.status,
        "preenchimento": preenchimento(cabeca.respostas),
        "pode_editar": cabeca.status == "rascunho" and dentro_da_janela,
        "pode_submeter": cabeca.status == "rascunho" and dentro_da_janela,
        "pode_corrigir": cabeca.status == "submetida" and dentro_da_janela,
        "pode_revisar": (
            usuario.perfil == "profissional" and responsavel
            and cabeca.status == "submetida" and cabeca.revisada_em is None
        ),
        "revisada_em": cabeca.revisada_em,
        "revisada_por": (
            {"id": cabeca.revisada_por.id, "nome": cabeca.revisada_por.nome}
            if cabeca.revisada_por is not None else None
        ),
        "versoes": [_para_versao(v) for v in versoes],
    }


def indicador(db: Session | None, consulta: Consulta, usuario: Usuario) -> dict | None:
    """Indicador nas listagens (SPEC seção 6): metadados, nunca conteúdo.

    Paciente da consulta vê o estado completo (inclusive rascunho); profissional vê apenas
    quando há versão submetida em consulta sua; demais perfis não recebem nada.
    """
    if db is None:
        return None
    if usuario.perfil == "paciente":
        if consulta.paciente_id != usuario.id:
            return None
    elif usuario.perfil == "profissional":
        if consulta.profissional.usuario_id != usuario.id:
            return None
    else:
        return None
    atual = _atual(db, consulta.id)
    if atual is None:
        return None
    if usuario.perfil == "profissional" and atual.status != "submetida":
        return None
    return {
        "status": atual.status,
        "versao": atual.versao,
        "preenchimento": preenchimento(atual.respostas),
        "revisada": atual.revisada_em is not None,
    }
