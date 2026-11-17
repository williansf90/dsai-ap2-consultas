"""Lista de espera inteligente.

Concorrência (protocolo de locks com ordem fixa, ver SPEC):
1. Ordem global: linha da CONSULTA (SELECT ... FOR UPDATE OF consultas, com releitura
   do estado) → linha do PROFISSIONAL → linhas de oferta. `cancelar()`/`remarcar()`
   bloqueiam a consulta primeiro (`obter_para_transicao`) e só depois o profissional —
   a mesma ordem usada pelo atendimento, o que evita deadlocks e transições baseadas em
   estado obsoleto.
2. A exclusividade de ofertas pendentes por intervalo conflitante é verificada sob o
   lock do profissional; antes de criar oferta para um intervalo, as pendentes VENCIDAS
   conflitantes são expiradas de forma direcionada (`_expirar_vencidas_do_intervalo`),
   sem depender do lote de 50 do reaper.
3. A criação de oferta roda em savepoint (`_criar_oferta_isolada`): duplicidade esperada
   de oferta não derruba a transação maior nem gera notificação duplicada; o índice único
   parcial cobre o caso de horários idênticos.
4. `processar()` (reaper) faz commit do próprio trabalho e deve ser chamado apenas
   quando a sessão não tem escrita pendente.
"""
from datetime import date, datetime, time, timedelta

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agendamento.models import Consulta
from app.agendamento.schemas import MarcarIn
from app.agendamento.service import (
    CONSTRAINT_OFERTA_INSCRICAO_VAGA,
    CONSTRAINT_OFERTA_PENDENTE_INICIO,
    _commit,
    _criar,
    _horario_livre,
    _nome_constraint,
    _validar_paciente,
    com_permissoes,
)
from app.atendimento.service import _validar_acesso_unidade
from app.auth.models import Usuario
from app.busca.service import TURNOS
from app.clinicas.models import Especialidade, Profissional, TipoConsulta, Unidade
from app.core.erros import Conflito, NaoEncontrado, RegraViolada
from app.core.paginacao import paginar
from app.core.tempo import FUSO_LOCAL, agora_utc
from app.espera.models import InscricaoEspera, OfertaVaga
from app.notificacoes.service import notificar_consulta_marcada, notificar_oferta_vaga

PRAZO_PADRAO = timedelta(hours=24)
ANTECEDENCIA_ACEITE = timedelta(hours=2)  # igual à antecedência mínima do agendamento
MAX_INSCRICOES_ATIVAS = 5
POR_PAGINA = 10
LIMITE_REAPER = 50


# ---------- apoio ----------

def _turno_de(inicio) -> str | None:
    hora = inicio.astimezone(FUSO_LOCAL).hour
    for nome, (ini, fim) in TURNOS.items():
        if ini <= hora < fim:
            return nome
    return None


def _inicio_do_dia(d: date) -> datetime:
    return datetime.combine(d, time.min, FUSO_LOCAL)


def _ref(modelo) -> dict:
    return {"id": modelo.id, "nome": modelo.nome}


def _inscricao_out(inscricao: InscricaoEspera) -> dict:
    return {
        "id": inscricao.id,
        "especialidade": _ref(inscricao.especialidade),
        "tipo_consulta": _ref(inscricao.tipo_consulta) if inscricao.tipo_consulta else None,
        "profissional": _ref(inscricao.profissional) if inscricao.profissional else None,
        "unidade": _ref(inscricao.unidade) if inscricao.unidade else None,
        "data_inicio": inscricao.data_inicio,
        "data_fim": inscricao.data_fim,
        "periodo": inscricao.periodo,
        "status": inscricao.status,
        "criado_em": inscricao.criado_em,
    }


def _oferta_out(oferta: OfertaVaga) -> dict:
    return {
        "id": oferta.id,
        "status": oferta.status,
        "inicio": oferta.inicio,
        "fim": oferta.fim,
        "expira_em": oferta.expira_em,
        "respondida_em": oferta.respondida_em,
        "criado_em": oferta.criado_em,
        "profissional": _ref(oferta.profissional),
        "unidade": _ref(oferta.unidade),
        "tipo_consulta": _ref(oferta.tipo_consulta),
        "especialidade": _ref(oferta.tipo_consulta.especialidade),
        "inscricao_id": oferta.inscricao_id,
    }


def _oferta_pendente_sobreposta(db: Session, profissional_id: int, inicio, fim) -> bool:
    """Exige o lock do profissional. Pendente vencida não bloqueia nova oferta."""
    return (
        db.scalar(
            select(OfertaVaga.id).where(
                OfertaVaga.profissional_id == profissional_id,
                OfertaVaga.status == "pendente",
                OfertaVaga.expira_em > agora_utc(),
                OfertaVaga.inicio < fim,
                OfertaVaga.fim > inicio,
            ).limit(1)
        )
        is not None
    )


# ---------- inscrições ----------

def criar_inscricao(db: Session, paciente: Usuario, dados) -> InscricaoEspera:
    especialidade = db.get(Especialidade, dados.especialidade_id)
    if especialidade is None:
        raise NaoEncontrado("Especialidade não encontrada.")
    tipo = db.get(TipoConsulta, dados.tipo_consulta_id) if dados.tipo_consulta_id else None
    if dados.tipo_consulta_id and (tipo is None or tipo.especialidade_id != especialidade.id):
        raise RegraViolada("O tipo de consulta não pertence à especialidade escolhida.")
    profissional = db.get(Profissional, dados.profissional_id) if dados.profissional_id else None
    if dados.profissional_id:
        if profissional is None or not profissional.ativo:
            raise NaoEncontrado("Profissional não encontrado.")
        if especialidade.id not in {e.id for e in profissional.especialidades}:
            raise RegraViolada("O profissional não atende a especialidade escolhida.")
    unidade = db.get(Unidade, dados.unidade_id) if dados.unidade_id else None
    if dados.unidade_id and (unidade is None or not unidade.ativa):
        raise NaoEncontrado("Unidade não encontrada.")
    if profissional and dados.unidade_id and unidade.id not in {u.id for u in profissional.unidades}:
        raise RegraViolada("O profissional não atende na unidade escolhida.")
    if dados.data_inicio > dados.data_fim:
        raise RegraViolada("A data inicial deve ser igual ou anterior à final.")
    ativas = db.scalar(
        select(func.count()).select_from(InscricaoEspera).where(
            InscricaoEspera.paciente_id == paciente.id, InscricaoEspera.status == "ativa"
        )
    )
    if ativas >= MAX_INSCRICOES_ATIVAS:
        raise RegraViolada(f"Limite de {MAX_INSCRICOES_ATIVAS} inscrições ativas atingido.")
    inscricao = InscricaoEspera(
        paciente_id=paciente.id,
        especialidade_id=especialidade.id,
        tipo_consulta_id=dados.tipo_consulta_id,
        profissional_id=dados.profissional_id,
        unidade_id=dados.unidade_id,
        data_inicio=dados.data_inicio,
        data_fim=dados.data_fim,
        periodo=dados.periodo,
        status="ativa",
    )
    db.add(inscricao)
    try:
        db.commit()
    except IntegrityError as exc:  # índice único parcial de critérios completos
        db.rollback()
        raise Conflito("Já existe uma inscrição ativa com esses critérios.") from exc
    return inscricao


def minhas_inscricoes(db: Session, paciente: Usuario) -> list[dict]:
    inscricoes = db.scalars(
        select(InscricaoEspera)
        .where(InscricaoEspera.paciente_id == paciente.id)
        .order_by(InscricaoEspera.criado_em.desc(), InscricaoEspera.id.desc())
    )
    return [_inscricao_out(i) for i in inscricoes]


def cancelar_inscricao(db: Session, inscricao_id: int, paciente: Usuario) -> None:
    inscricao = db.get(InscricaoEspera, inscricao_id)
    if inscricao is None or inscricao.paciente_id != paciente.id:
        raise NaoEncontrado("Inscrição não encontrada.")
    if inscricao.status != "ativa":
        raise RegraViolada(f"Inscrição com status '{inscricao.status}' não pode ser cancelada.")
    inscricao.status = "cancelada"
    db.commit()


def opcoes(db: Session) -> dict:
    return {
        "especialidades": [
            {"id": e.id, "nome": e.nome, "tipos": [{"id": t.id, "nome": t.nome} for t in e.tipos]}
            for e in db.scalars(select(Especialidade).order_by(Especialidade.nome))
        ],
        "unidades": [
            {"id": u.id, "nome": u.nome}
            for u in db.scalars(select(Unidade).where(Unidade.ativa.is_(True)).order_by(Unidade.nome))
        ],
    }


# ---------- matching e criação de ofertas ----------

def _candidatos(db: Session, consulta: Consulta) -> list[InscricaoEspera]:
    """Inscrições ativas compatíveis com a vaga, em FIFO, a mais antiga por paciente,
    pulando quem já recebeu oferta desta vaga e quem não pode marcar agora."""
    dia = consulta.inicio.astimezone(FUSO_LOCAL).date()
    turno = _turno_de(consulta.inicio)
    tipo = consulta.tipo_consulta
    base = select(InscricaoEspera).where(
        InscricaoEspera.status == "ativa",
        InscricaoEspera.especialidade_id == tipo.especialidade_id,
        InscricaoEspera.data_inicio <= dia,
        InscricaoEspera.data_fim >= dia,
        or_(InscricaoEspera.tipo_consulta_id.is_(None), InscricaoEspera.tipo_consulta_id == tipo.id),
        or_(InscricaoEspera.profissional_id.is_(None), InscricaoEspera.profissional_id == consulta.profissional_id),
        or_(InscricaoEspera.unidade_id.is_(None), InscricaoEspera.unidade_id == consulta.unidade_id),
        or_(InscricaoEspera.periodo.is_(None), InscricaoEspera.periodo == turno),
    ).order_by(InscricaoEspera.criado_em, InscricaoEspera.id)
    ja_ofertados = set(
        db.scalars(
            select(InscricaoEspera.paciente_id)
            .join(OfertaVaga, OfertaVaga.inscricao_id == InscricaoEspera.id)
            .where(OfertaVaga.consulta_origem_id == consulta.id)
        )
    )
    vistos: set[int] = set()
    candidatos = []
    for inscricao in db.scalars(base):
        if inscricao.paciente_id in vistos or inscricao.paciente_id in ja_ofertados:
            continue
        vistos.add(inscricao.paciente_id)
        try:
            # filtra quem não conseguiria aceitar (sobreposição, limite, bloqueio por faltas)
            _validar_paciente(db, inscricao.paciente, consulta.inicio, consulta.fim, pela_web=True)
        except RegraViolada:
            continue
        candidatos.append(inscricao)
    return candidatos


def _criar_oferta(db: Session, inscricao: InscricaoEspera, consulta: Consulta) -> OfertaVaga | None:
    agora = agora_utc()
    expira_em = min(agora + PRAZO_PADRAO, consulta.inicio - ANTECEDENCIA_ACEITE)
    if expira_em <= agora:
        return None
    oferta = OfertaVaga(
        inscricao_id=inscricao.id,
        consulta_origem_id=consulta.id,
        profissional_id=consulta.profissional_id,
        unidade_id=consulta.unidade_id,
        tipo_consulta_id=consulta.tipo_consulta_id,
        inicio=consulta.inicio,
        fim=consulta.fim,
        status="pendente",
        expira_em=expira_em,
    )
    db.add(oferta)
    db.flush()
    notificar_oferta_vaga(
        db, inscricao.paciente_id, consulta.id, oferta.id,
        variaveis={
            "profissional": consulta.profissional.nome,
            "tipo_consulta": consulta.tipo_consulta.nome,
            "unidade": consulta.unidade.nome,
            "data_hora": consulta.inicio,
            "prazo": expira_em,
        },
    )
    return oferta


def _bloquear_profissional(db: Session, profissional_id: int) -> Profissional:
    return db.scalar(select(Profissional).where(Profissional.id == profissional_id).with_for_update())


VAGA_JA_OFERTADA = object()  # sentinela: já existe pendente para o intervalo (savepoint)


def _expirar_vencidas_do_intervalo(db: Session, profissional_id: int, inicio, fim) -> int:
    """Expira as ofertas pendentes vencidas que conflitem com o intervalo, sob o lock do
    profissional. Complementa o reaper, limitado a 50 por execução: sem isto, uma oferta
    vencida fora do lote manteria o par (profissional_id, inicio) ocupado no índice único
    parcial e a nova oferta falharia com IntegrityError, impedindo o avanço da lista."""
    agora = agora_utc()
    vencidas = list(
        db.scalars(
            select(OfertaVaga)
            .where(
                OfertaVaga.profissional_id == profissional_id,
                OfertaVaga.status == "pendente",
                OfertaVaga.expira_em <= agora,
                OfertaVaga.inicio < fim,
                OfertaVaga.fim > inicio,
            )
            .execution_options(populate_existing=True)
        )
    )
    for oferta in vencidas:
        oferta.status = "expirada"
        oferta.respondida_em = agora
    if vencidas:
        db.flush()
    return len(vencidas)


def _criar_oferta_isolada(db: Session, inscricao: InscricaoEspera, consulta: Consulta) -> OfertaVaga | None:
    """Cria a oferta em savepoint: duplicidade esperada de oferta (índice único) não
    derruba a transação maior (cancelamento/remarcação) nem gera notificação duplicada.
    Outras violações de integridade continuam sendo erros."""
    try:
        with db.begin_nested():
            return _criar_oferta(db, inscricao, consulta)
    except IntegrityError as exc:
        nome = _nome_constraint(exc)
        if nome == CONSTRAINT_OFERTA_PENDENTE_INICIO:
            return VAGA_JA_OFERTADA  # já existe pendente para o mesmo início
        if nome == CONSTRAINT_OFERTA_INSCRICAO_VAGA:
            return None  # este paciente já recebeu oferta desta vaga
        raise


def liberar_vaga(db: Session, consulta: Consulta) -> None:
    """Cria a oferta da vaga liberada. Chamado DENTRO da transação do cancelamento/
    remarcação (que já detém o lock da consulta); não faz commit. Exige que `processar()`
    já tenha rodado antes das escritas."""
    agora = agora_utc()
    if consulta.inicio <= agora + ANTECEDENCIA_ACEITE:
        return
    _bloquear_profissional(db, consulta.profissional_id)
    _expirar_vencidas_do_intervalo(db, consulta.profissional_id, consulta.inicio, consulta.fim)
    if _oferta_pendente_sobreposta(db, consulta.profissional_id, consulta.inicio, consulta.fim):
        return
    for inscricao in _candidatos(db, consulta):
        resultado = _criar_oferta_isolada(db, inscricao, consulta)
        if resultado is VAGA_JA_OFERTADA or resultado is not None:
            return


def _avancar(db: Session, oferta: OfertaVaga, profissional: Profissional) -> None:
    """Próximo candidato para a vaga da oferta finalizada. Profissional já bloqueado."""
    _expirar_vencidas_do_intervalo(db, oferta.profissional_id, oferta.inicio, oferta.fim)
    if _oferta_pendente_sobreposta(db, oferta.profissional_id, oferta.inicio, oferta.fim):
        return
    tipo = db.get(TipoConsulta, oferta.tipo_consulta_id)
    if not _horario_livre(db, profissional, tipo.duracao_min, oferta.inicio, oferta.unidade_id):
        return
    consulta = db.get(Consulta, oferta.consulta_origem_id)
    if consulta is None:
        return
    for inscricao in _candidatos(db, consulta):
        resultado = _criar_oferta_isolada(db, inscricao, consulta)
        if resultado is VAGA_JA_OFERTADA or resultado is not None:
            return


def invalidar_ofertas_sobrepostas(db: Session, profissional_id: int, inicio, fim, exceto_oferta_id=None) -> int:
    """Agendamento ocupou um intervalo: ofertas pendentes sobrepostas viram `indisponivel`.
    Chamado dentro da transação do agendamento, sob o lock do profissional."""
    resultado = db.execute(
        update(OfertaVaga)
        .where(
            OfertaVaga.profissional_id == profissional_id,
            OfertaVaga.status == "pendente",
            OfertaVaga.inicio < fim,
            OfertaVaga.fim > inicio,
            OfertaVaga.id != (exceto_oferta_id or 0),
        )
        .values(status="indisponivel", respondida_em=agora_utc())
    )
    return resultado.rowcount


# ---------- aceite, recusa e reaper ----------

def aceitar(db: Session, oferta_id: int, paciente: Usuario) -> dict:
    processar(db)  # expira vencidas (inclusive esta) antes de qualquer escrita
    alvo = db.scalar(select(OfertaVaga).where(OfertaVaga.id == oferta_id))
    if alvo is None or alvo.inscricao.paciente_id != paciente.id:
        raise NaoEncontrado("Oferta não encontrada.")
    profissional = _bloquear_profissional(db, alvo.profissional_id)
    db.expire(alvo)  # descarta a leitura sem lock: a reconsulta FOR UPDATE deve ver a versão atual
    oferta = db.scalar(select(OfertaVaga).where(OfertaVaga.id == oferta_id).with_for_update(of=OfertaVaga))
    agora = agora_utc()
    if oferta.status == "indisponivel":
        raise Conflito("O horário já foi ocupado. A oferta não está mais disponível.")
    if oferta.status != "pendente":
        raise RegraViolada("Esta oferta não está mais pendente.")
    if oferta.expira_em <= agora:
        oferta.status = "expirada"
        oferta.respondida_em = agora
        db.commit()
        raise RegraViolada("O prazo para aceitar esta oferta expirou.")
    if oferta.inscricao.status != "ativa":
        oferta.status = "indisponivel"
        oferta.respondida_em = agora
        db.commit()
        raise RegraViolada("A inscrição desta oferta não está mais ativa.")
    tipo = db.get(TipoConsulta, oferta.tipo_consulta_id)
    if not _horario_livre(db, profissional, tipo.duracao_min, oferta.inicio, oferta.unidade_id):
        # vaga ocupada por terceiro: persiste o estado e devolve conflito controlado
        oferta.status = "indisponivel"
        oferta.respondida_em = agora
        db.commit()
        raise Conflito("O horário já foi ocupado. A oferta não está mais disponível.")
    dados = MarcarIn(
        profissional_id=oferta.profissional_id,
        unidade_id=oferta.unidade_id,
        tipo_consulta_id=oferta.tipo_consulta_id,
        inicio=oferta.inicio,
        forma_pagamento="particular",
        paciente_id=paciente.id,
    )
    try:
        consulta = _criar(db, paciente, paciente, dados, oferta_id=oferta.id)
        oferta.status = "aceita"
        oferta.respondida_em = agora
        oferta.consulta_criada_id = consulta.id
        notificar_consulta_marcada(db, paciente, consulta)
        _commit(db)
    except Conflito:
        # corrida extrema no índice único: persiste indisponivel sem perder o estado
        db.rollback()
        atual = db.scalar(select(OfertaVaga).where(OfertaVaga.id == oferta_id).with_for_update(of=OfertaVaga))
        atual.status = "indisponivel"
        atual.respondida_em = agora_utc()
        db.commit()
        raise Conflito("O horário já foi ocupado. A oferta não está mais disponível.")
    return com_permissoes(consulta, paciente)


def recusar(db: Session, oferta_id: int, paciente: Usuario) -> None:
    processar(db)
    alvo = db.scalar(select(OfertaVaga).where(OfertaVaga.id == oferta_id))
    if alvo is None or alvo.inscricao.paciente_id != paciente.id:
        raise NaoEncontrado("Oferta não encontrada.")
    profissional = _bloquear_profissional(db, alvo.profissional_id)
    db.expire(alvo)  # descarta a leitura sem lock: a reconsulta FOR UPDATE deve ver a versão atual
    oferta = db.scalar(select(OfertaVaga).where(OfertaVaga.id == oferta_id).with_for_update(of=OfertaVaga))
    agora = agora_utc()
    if oferta.status != "pendente":
        raise RegraViolada("Esta oferta não está mais pendente.")
    if oferta.expira_em <= agora:
        oferta.status = "expirada"
        oferta.respondida_em = agora
        db.commit()
        raise RegraViolada("O prazo desta oferta expirou.")
    oferta.status = "recusada"
    oferta.respondida_em = agora
    db.flush()  # o avanço precisa enxergar a oferta já fora de 'pendente'
    _avancar(db, oferta, profissional)
    db.commit()


def processar(db: Session) -> dict:
    """Reaper lazy: expira inscrições e ofertas vencidas e avança para o próximo candidato.

    Faz commit do próprio trabalho — chamar apenas quando a sessão não tem escrita
    pendente. Idempotente: a dupla checagem sob o lock do profissional impede
    processamento duplicado em requisições concorrentes.
    """
    agora = agora_utc()
    hoje = agora.astimezone(FUSO_LOCAL).date()
    expiradas_inscricoes = db.execute(
        update(InscricaoEspera)
        .where(InscricaoEspera.status == "ativa", InscricaoEspera.data_fim < hoje)
        .values(status="expirada")
    ).rowcount
    vencidas = list(
        db.scalars(
            select(OfertaVaga.id)
            .where(OfertaVaga.status == "pendente", OfertaVaga.expira_em <= agora)
            .order_by(OfertaVaga.id)
            .limit(LIMITE_REAPER)
        )
    )
    processadas = 0
    for oferta_id in vencidas:
        alvo = db.scalar(select(OfertaVaga).where(OfertaVaga.id == oferta_id))
        if alvo is None:
            continue
        _bloquear_profissional(db, alvo.profissional_id)
        db.expire(alvo)  # a reconsulta FOR UPDATE deve ver a versão atual (outra requisição pode ter mudado)
        oferta = db.scalar(
            select(OfertaVaga).where(OfertaVaga.id == oferta_id).with_for_update(of=OfertaVaga, skip_locked=True)
        )
        if oferta is None or oferta.status != "pendente" or oferta.expira_em > agora:
            continue
        oferta.status = "expirada"
        oferta.respondida_em = agora
        db.flush()  # o avanço precisa enxergar a oferta já fora de 'pendente'
        _avancar(db, oferta, db.get(Profissional, oferta.profissional_id))
        db.commit()
        processadas += 1
    if expiradas_inscricoes and processadas == 0:
        db.commit()
    return {"inscricoes_expiradas": expiradas_inscricoes, "ofertas_processadas": processadas}


# ---------- listagens ----------

def minhas_ofertas(db: Session, paciente: Usuario, status: str | None, pagina: int, por_pagina: int) -> dict:
    processar(db)
    base = (
        select(OfertaVaga)
        .join(InscricaoEspera, InscricaoEspera.id == OfertaVaga.inscricao_id)
        .where(InscricaoEspera.paciente_id == paciente.id)
        .order_by(
            case((OfertaVaga.status == "pendente", 0), else_=1),
            OfertaVaga.criado_em.desc(),
            OfertaVaga.id.desc(),
        )
    )
    if status:
        base = base.where(OfertaVaga.status == status)
    dados = paginar(db, base, pagina, por_pagina)
    dados["itens"] = [_oferta_out(o) for o in dados["itens"]]
    return dados


def painel_inscricoes(
    db: Session, usuario: Usuario, unidade_id: int, filtros: dict, pagina: int, por_pagina: int
) -> dict:
    _validar_acesso_unidade(db, usuario, unidade_id)
    base = (
        select(InscricaoEspera)
        .where(
            or_(InscricaoEspera.unidade_id.is_(None), InscricaoEspera.unidade_id == unidade_id)
        )
        .order_by(InscricaoEspera.criado_em.desc(), InscricaoEspera.id.desc())
    )
    if filtros.get("status"):
        base = base.where(InscricaoEspera.status == filtros["status"])
    if filtros.get("especialidade_id"):
        base = base.where(InscricaoEspera.especialidade_id == filtros["especialidade_id"])
    if filtros.get("profissional_id"):
        base = base.where(
            or_(
                InscricaoEspera.profissional_id.is_(None),
                InscricaoEspera.profissional_id == filtros["profissional_id"],
            )
        )
    if filtros.get("data_inicio"):
        base = base.where(InscricaoEspera.data_fim >= filtros["data_inicio"])
    if filtros.get("data_fim"):
        base = base.where(InscricaoEspera.data_inicio <= filtros["data_fim"])
    dados = paginar(db, base, pagina, por_pagina)
    dados["itens"] = [{"paciente": _ref(i.paciente), **_inscricao_out(i)} for i in dados["itens"]]
    return dados


def painel_ofertas(
    db: Session, usuario: Usuario, unidade_id: int, filtros: dict, pagina: int, por_pagina: int
) -> dict:
    _validar_acesso_unidade(db, usuario, unidade_id)
    processar(db)
    base = (
        select(OfertaVaga)
        .where(OfertaVaga.unidade_id == unidade_id)
        .order_by(
            case((OfertaVaga.status == "pendente", 0), else_=1),
            OfertaVaga.criado_em.desc(),
            OfertaVaga.id.desc(),
        )
    )
    if filtros.get("status"):
        base = base.where(OfertaVaga.status == filtros["status"])
    if filtros.get("especialidade_id"):
        base = base.join(TipoConsulta, TipoConsulta.id == OfertaVaga.tipo_consulta_id).where(
            TipoConsulta.especialidade_id == filtros["especialidade_id"]
        )
    if filtros.get("profissional_id"):
        base = base.where(OfertaVaga.profissional_id == filtros["profissional_id"])
    if filtros.get("data_inicio"):
        base = base.where(OfertaVaga.inicio >= _inicio_do_dia(filtros["data_inicio"]))
    if filtros.get("data_fim"):
        base = base.where(OfertaVaga.inicio < _inicio_do_dia(filtros["data_fim"] + timedelta(days=1)))
    dados = paginar(db, base, pagina, por_pagina)
    dados["itens"] = [_oferta_out(o) for o in dados["itens"]]
    return dados
