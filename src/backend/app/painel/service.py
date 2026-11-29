"""Painel de chamadas: senha de atendimento no check-in e registro das chamadas.

Concorrência (SPEC/2026-11-28-painel-de-chamadas.md, RN1.3): o próximo número da senha é
calculado sob o lock FOR UPDATE da linha da UNIDADE (sempre o último lock da ordem do
projeto: consulta → profissional → unidade). O índice único parcial
uq_senhas_atendimento_unidade_dia é a rede de segurança no banco.
"""
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agendamento.models import STATUS_ATIVOS, Consulta
from app.atendimento.models import recepcao_unidade
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.clinicas.models import Unidade
from app.core.erros import Proibido, RegraViolada
from app.core.tempo import FUSO_LOCAL, agora_utc
from app.painel.models import ChamadaPainel, SenhaAtendimento

MAX_SENHAS_DIA = 999
LIMITE_CHAMADAS = 20


# ---------- senha de atendimento (RN1) ----------

def _proxima_senha(db: Session, unidade_id: int, dia: date) -> str:
    atual = db.scalar(select(func.max(SenhaAtendimento.senha)).where(
        SenhaAtendimento.unidade_id == unidade_id, SenhaAtendimento.dia == dia,
    ))
    proxima = (int(atual) + 1) if atual else 1
    if proxima > MAX_SENHAS_DIA:
        raise RegraViolada(f"Limite diário de {MAX_SENHAS_DIA} senhas desta unidade atingido.")
    return f"{proxima:03d}"


def gerar_senha(db: Session, consulta: Consulta) -> SenhaAtendimento:
    """Gera e persiste a senha do check-in na transação corrente (RN1.1/RN1.2/RN1.3).

    O lock da unidade serializa os check-ins simultâneos da mesma unidade; o índice único
    uq_senhas_atendimento_unidade_dia cobre qualquer caminho que escape ao lock.
    """
    db.scalar(select(Unidade).where(Unidade.id == consulta.unidade_id).with_for_update())
    dia = consulta.inicio.astimezone(FUSO_LOCAL).date()
    senha = SenhaAtendimento(
        consulta_id=consulta.id, unidade_id=consulta.unidade_id, dia=dia,
        senha=_proxima_senha(db, consulta.unidade_id, dia),
    )
    db.add(senha)
    # expire_on_commit=False: descarta a leitura anterior do relacionamento para que a
    # consulta serializada após o commit enxergue a senha recém-criada
    db.expire(consulta, ["senha"])
    return senha


def senha_da_consulta(db: Session, consulta_id: int) -> SenhaAtendimento | None:
    return db.scalar(select(SenhaAtendimento).where(SenhaAtendimento.consulta_id == consulta_id))


# ---------- registro de chamadas (RN2) ----------

def registrar_chamada(db: Session, *, consulta: Consulta, autor: Usuario) -> ChamadaPainel:
    """Registra a chamada na mesma transação do `chamar` (RN2.1); histórico nunca é
    apagado (RN2.2). Consulta legada sem senha tem a senha gerada aqui (RN2.3)."""
    senha = senha_da_consulta(db, consulta.id)
    if senha is None:
        senha = gerar_senha(db, consulta)  # RN2.3: fallback sob o lock da unidade
    chamada = ChamadaPainel(
        consulta_id=consulta.id, unidade_id=consulta.unidade_id, sala_id=consulta.sala_id,
        senha=senha.senha, chamado_por_id=autor.id, chamado_em=agora_utc(),
    )
    db.add(chamada)
    db.flush()  # id disponível para os detalhes da auditoria
    registrar_auditoria(  # RN2.4
        db, acao="consulta.chamar", entidade="consulta", entidade_id=consulta.id,
        unidade_id=consulta.unidade_id, usuario=autor,
        detalhes={"senha": senha.senha, "sala_id": consulta.sala_id,
                  "chamada_id": chamada.id, "chamado_em": chamada.chamado_em.isoformat()},
    )
    return chamada


# ---------- consulta do painel (RN3) ----------

def _validar_acesso(db: Session, usuario: Usuario, unidade_id: int) -> None:
    """RN4.1: admin, qualquer unidade; recepção, somente vinculadas (403 caso contrário)."""
    if usuario.perfil != "admin" and db.scalar(
        select(recepcao_unidade.c.unidade_id).where(
            recepcao_unidade.c.usuario_id == usuario.id,
            recepcao_unidade.c.unidade_id == unidade_id,
        )
    ) is None:
        raise Proibido("Você não tem acesso ao painel desta unidade.")


def chamadas_recentes(
    db: Session, usuario: Usuario, *, unidade_id: int, data: date | None = None,
) -> list[dict]:
    """RN3: chamadas do dia da unidade cujas consultas ainda estão ativas; a mais recente
    de cada consulta; nenhum dado pessoal na resposta."""
    _validar_acesso(db, usuario, unidade_id)
    dia = data or agora_utc().astimezone(FUSO_LOCAL).date()
    inicio = datetime.combine(dia, time.min, FUSO_LOCAL)
    fim = inicio + timedelta(days=1)
    # DISTINCT ON (consulta_id) → a chamada mais recente de cada consulta (RN3.3)
    chamadas = db.scalars(
        select(ChamadaPainel)
        .where(
            ChamadaPainel.unidade_id == unidade_id,
            ChamadaPainel.chamado_em >= inicio,
            ChamadaPainel.chamado_em < fim,
            # RN3.1: consultas finalizadas/canceladas/faltantes não são chamadas atuais
            ChamadaPainel.consulta.has(Consulta.status.in_(STATUS_ATIVOS)),
        )
        .distinct(ChamadaPainel.consulta_id)
        .order_by(ChamadaPainel.consulta_id, ChamadaPainel.chamado_em.desc(), ChamadaPainel.id.desc())
    ).all()
    itens = []
    for chamada in sorted(chamadas, key=lambda c: c.chamado_em, reverse=True)[:LIMITE_CHAMADAS]:
        consulta = chamada.consulta
        sala = consulta.sala
        itens.append({
            "senha": chamada.senha,
            "sala": {"nome": sala.nome, "codigo": sala.codigo} if sala is not None else None,
            "chamado_em": chamada.chamado_em,
            "status": consulta.status,
        })
    return itens
