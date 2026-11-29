"""Gestão de salas: cadastro, alocação automática na transação da consulta e ocupação.

Concorrência (SPEC/2026-11-28-gestao-de-salas-e-recursos.md, RN3): a alocação roda sob o
lock FOR UPDATE da linha da UNIDADE, adquirido depois do lock do profissional (ordem única
do projeto: consulta → profissional → unidade). Duas criações simultâneas na mesma unidade
são serializadas; o índice parcial uq_consultas_sala_inicio_ativa é a rede de segurança no
banco (IntegrityError → 409).
"""
import re
from datetime import date, datetime, time, timedelta

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agendamento.models import STATUS_ATIVOS, Consulta
from app.atendimento.models import recepcao_unidade
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.clinicas.models import Unidade
from app.core.erros import Conflito, NaoEncontrado, Proibido, RegraViolada
from app.core.paginacao import paginar
from app.core.tempo import FUSO_LOCAL, agora_utc
from app.salas.models import MAX_CODIGO, MAX_NOME, TIPOS_SALA, Sala

POR_PAGINA_SALAS = 20
ORDENS = {"nome": "nome", "-nome": "nome", "recentes": "criado_em"}
MSG_SEM_SALA = "Nenhuma sala disponível nesta unidade para o horário escolhido."
MSG_CODIGO_DUPLICADO = "Já existe uma sala com este código nesta unidade."


def _nome_constraint(exc: IntegrityError) -> str | None:
    diag = getattr(getattr(exc, "orig", None), "diag", None)
    nome = getattr(diag, "constraint_name", None) if diag is not None else None
    if nome:
        return nome
    busca = re.search(r'"(uq_[a-z_]+)"', str(getattr(exc, "orig", exc)))
    return busca.group(1) if busca else None


def obter(db: Session, sala_id: int) -> Sala:
    sala = db.get(Sala, sala_id)
    if sala is None:
        raise NaoEncontrado("Sala não encontrada.")
    return sala


def _unidade_locked(db: Session, unidade_id: int) -> Unidade:
    """Lock na linha da unidade: serializa alocações de sala (RN3.2)."""
    unidade = db.scalar(select(Unidade).where(Unidade.id == unidade_id).with_for_update())
    if unidade is None:
        raise NaoEncontrado("Unidade não encontrada.")
    return unidade


def _validar_dados(dados: dict) -> dict:
    nome = (dados.get("nome") or "").strip()
    if not nome:
        raise RegraViolada("Informe o nome da sala.")
    if len(nome) > MAX_NOME:
        raise RegraViolada(f"O nome da sala deve ter no máximo {MAX_NOME} caracteres.")
    codigo = (dados.get("codigo") or "").strip().upper()
    if not codigo:
        raise RegraViolada("Informe o código da sala.")
    if len(codigo) > MAX_CODIGO:
        raise RegraViolada(f"O código da sala deve ter no máximo {MAX_CODIGO} caracteres.")
    tipo = dados.get("tipo") or "consultorio"
    if tipo not in TIPOS_SALA:
        raise RegraViolada("Tipo de sala inválido. Use consultorio, procedimento ou outro.")
    return {**dados, "nome": nome, "codigo": codigo, "tipo": tipo}


# ---------- alocação automática (chamada dentro da transação da consulta) ----------

def alocar(db: Session, *, unidade_id: int, inicio: datetime, fim: datetime) -> int | None:
    """RN2/RN3: seleciona uma sala ativa e livre no intervalo, sob o lock da unidade.

    Retorna o id da sala reservada ou None quando a unidade não tem salas cadastradas
    (RN2.2: o fluxo atual é preservado, sem lock). Sem sala disponível, levanta 409 (RN2.3).

    O lock da unidade é adquirido ANTES do INSERT da consulta: o INSERT toma FOR KEY SHARE
    na unidade (FK) e o upgrade posterior de duas transações simultâneas causaria deadlock
    (ambas seguram KEY SHARE e esperam FOR UPDATE uma da outra).
    """
    if db.scalar(select(Sala.id).where(Sala.unidade_id == unidade_id).limit(1)) is None:
        return None  # RN2.2: sem salas cadastradas, preserva o fluxo atual
    _unidade_locked(db, unidade_id)
    ocupando = (
        select(Consulta.id)
        .where(
            Consulta.sala_id == Sala.id,
            Consulta.status.in_(STATUS_ATIVOS),
            Consulta.inicio < fim,
            Consulta.fim > inicio,
        )
        .exists()
    )
    sala = db.scalar(
        select(Sala)
        .where(Sala.unidade_id == unidade_id, Sala.ativa.is_(True), ~ocupando)
        .order_by(Sala.nome, Sala.id)
        .limit(1)
        .execution_options(populate_existing=True)
    )
    if sala is None:
        raise Conflito(MSG_SEM_SALA)  # RN2.3
    return sala.id


def registrar_alocacao(db: Session, *, consulta: Consulta, usuario: Usuario | None) -> None:
    """RN6: audita a alocação na mesma transação; chamada após o flush da consulta
    (o id da consulta ainda não existe na hora da seleção)."""
    registrar_auditoria(
        db, acao="sala.alocar", entidade="sala", entidade_id=consulta.sala_id,
        unidade_id=consulta.unidade_id, usuario=usuario,
        detalhes={"consulta_id": consulta.id, "inicio": consulta.inicio.isoformat(),
                  "fim": consulta.fim.isoformat()},
    )


def liberar(db: Session, *, consulta: Consulta, usuario: Usuario | None, motivo: str) -> None:
    """RN4/RN6: registra a liberação na mesma transação da transição de status.

    A sala fica disponível porque o status deixa de ser ativo; `sala_id` permanece na
    consulta (histórico preservado).
    """
    if consulta.sala_id is None:
        return
    registrar_auditoria(
        db, acao="sala.liberar", entidade="sala", entidade_id=consulta.sala_id,
        unidade_id=consulta.unidade_id, usuario=usuario,
        detalhes={"consulta_id": consulta.id, "inicio": consulta.inicio.isoformat(),
                  "fim": consulta.fim.isoformat(), "motivo": motivo},
    )


# ---------- cadastro administrativo ----------

def _salvar_com_auditoria(db: Session, usuario: Usuario, sala: Sala, acao: str, antes: dict) -> None:
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if _nome_constraint(exc) == "uq_salas_unidade_codigo":
            raise Conflito(MSG_CODIGO_DUPLICADO) from exc
        raise
    registrar_auditoria(
        db, acao=acao, entidade="sala", entidade_id=sala.id, unidade_id=sala.unidade_id,
        usuario=usuario,
        detalhes=(antes | {"nome": sala.nome, "codigo": sala.codigo, "tipo": sala.tipo}),
    )
    db.commit()


def criar(db: Session, usuario: Usuario, dados) -> Sala:
    validados = _validar_dados(dados.model_dump())
    if db.get(Unidade, validados["unidade_id"]) is None:
        raise NaoEncontrado("Unidade não encontrada.")
    sala = Sala(unidade_id=validados["unidade_id"], nome=validados["nome"],
                codigo=validados["codigo"], tipo=validados["tipo"])
    db.add(sala)
    _salvar_com_auditoria(db, usuario, sala, "sala.criar", {})
    return sala


def editar(db: Session, usuario: Usuario, sala_id: int, dados) -> Sala:
    sala = obter(db, sala_id)
    validados = _validar_dados(
        {"nome": sala.nome, "codigo": sala.codigo, "tipo": sala.tipo}
        | dados.model_dump(exclude_unset=True)
    )
    antes = {"nome": sala.nome, "codigo": sala.codigo, "tipo": sala.tipo}
    sala.nome = validados["nome"]
    sala.codigo = validados["codigo"]
    sala.tipo = validados["tipo"]  # RN1.2: unidade_id nunca é alterado
    _salvar_com_auditoria(db, usuario, sala, "sala.editar", {"antes": antes})
    return sala


def _pendentes(db: Session, sala_id: int) -> list[Consulta]:
    return list(db.scalars(
        select(Consulta)
        .where(Consulta.sala_id == sala_id, Consulta.status.in_(STATUS_ATIVOS),
               Consulta.inicio > agora_utc())
        .order_by(Consulta.inicio)
    ))


def _conflito_pendentes(consultas: list[Consulta]) -> Conflito:
    return Conflito(
        "A sala tem consultas futuras. Remarque ou cancele antes de desativar.",
        consultas=[{"id": c.id, "inicio": c.inicio.isoformat(), "paciente": c.paciente.nome,
                    "profissional": c.profissional.nome} for c in consultas],
    )


def _mudar_ativa(db: Session, usuario: Usuario, sala_id: int, ativa: bool, acao: str) -> Sala:
    sala = obter(db, sala_id)
    if ativa == sala.ativa:
        raise RegraViolada(f"A sala já está {'ativa' if ativa else 'desativada'}.")
    if not ativa:
        pendentes = _pendentes(db, sala_id)
        if pendentes:
            raise _conflito_pendentes(pendentes)  # RN1.3
    sala.ativa = ativa
    registrar_auditoria(
        db, acao=acao, entidade="sala", entidade_id=sala.id, unidade_id=sala.unidade_id,
        usuario=usuario, detalhes={"nome": sala.nome, "codigo": sala.codigo},
    )
    db.commit()
    return sala


def desativar(db: Session, usuario: Usuario, sala_id: int) -> Sala:
    return _mudar_ativa(db, usuario, sala_id, False, "sala.desativar")


def reativar(db: Session, usuario: Usuario, sala_id: int) -> Sala:
    return _mudar_ativa(db, usuario, sala_id, True, "sala.reativar")


# ---------- consultas de salas e ocupação ----------

def _validar_tipo(tipo: str | None) -> str | None:
    if tipo is None:
        return None
    if tipo not in TIPOS_SALA:
        raise RegraViolada("Tipo de sala inválido. Use consultorio, procedimento ou outro.")
    return tipo


def listar(
    db: Session, usuario: Usuario, *, unidade_id: int | None = None, tipo: str | None = None,
    q: str | None = None, ordem: str = "nome", pagina: int = 1, por_pagina: int = POR_PAGINA_SALAS,
) -> dict:
    """Admin: todas as unidades. Recepção: somente as vinculadas (RN5.1)."""
    tipo = _validar_tipo(tipo)
    consulta = select(Sala)
    if usuario.perfil != "admin":
        vinculadas = select(recepcao_unidade.c.unidade_id).where(recepcao_unidade.c.usuario_id == usuario.id)
        consulta = consulta.where(Sala.unidade_id.in_(vinculadas))
        if unidade_id is not None and db.scalar(
            select(recepcao_unidade.c.unidade_id).where(
                recepcao_unidade.c.usuario_id == usuario.id,
                recepcao_unidade.c.unidade_id == unidade_id,
            )
        ) is None:
            raise Proibido("Você não tem acesso às salas desta unidade.")
    if unidade_id is not None:
        consulta = consulta.where(Sala.unidade_id == unidade_id)
    if tipo is not None:
        consulta = consulta.where(Sala.tipo == tipo)
    if q:
        busca = f"%{q.strip()}%"
        consulta = consulta.where(or_(Sala.nome.ilike(busca), Sala.codigo.ilike(busca)))
    if ordem not in ORDENS:
        raise RegraViolada("Ordenação inválida. Use nome, -nome ou recentes.")
    coluna = getattr(Sala, ORDENS[ordem])
    consulta = consulta.order_by(coluna.desc() if ordem in ("-nome", "recentes") else coluna, Sala.id)
    return paginar(db, consulta, pagina, por_pagina)


def ocupacao(db: Session, usuario: Usuario, *, unidade_id: int, data: date,
             tipo: str | None = None) -> list[dict]:
    """Ocupação do dia: consultas ativas com sala na unidade, por horário (RN5.1)."""
    tipo = _validar_tipo(tipo)
    if usuario.perfil != "admin" and db.scalar(
        select(recepcao_unidade.c.unidade_id).where(
            recepcao_unidade.c.usuario_id == usuario.id,
            recepcao_unidade.c.unidade_id == unidade_id,
        )
    ) is None:
        raise Proibido("Você não tem acesso às salas desta unidade.")
    inicio = datetime.combine(data, time.min, FUSO_LOCAL)
    fim = inicio + timedelta(days=1)
    consulta = select(Consulta).where(
        Consulta.unidade_id == unidade_id,
        Consulta.sala_id.is_not(None),
        Consulta.status.in_(STATUS_ATIVOS),
        Consulta.inicio < fim,
        Consulta.fim > inicio,
    )
    if tipo is not None:
        consulta = consulta.where(Consulta.sala.has(Sala.tipo == tipo))
    itens = db.scalars(consulta.order_by(Consulta.inicio, Consulta.id)).unique().all()
    return [
        {
            "consulta_id": c.id,
            "inicio": c.inicio,
            "fim": c.fim,
            "status": c.status,
            "paciente": {"id": c.paciente_id, "nome": c.paciente.nome},
            "profissional": {"id": c.profissional_id, "nome": c.profissional.nome},
            "tipo_consulta": {"id": c.tipo_consulta_id, "nome": c.tipo_consulta.nome},
            "sala": {"id": c.sala_id, "nome": c.sala.nome, "codigo": c.sala.codigo, "tipo": c.sala.tipo},
        }
        for c in itens
    ]
