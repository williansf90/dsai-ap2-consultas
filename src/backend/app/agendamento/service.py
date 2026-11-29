import re
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid5

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, object_session

from app.agenda.service import carregar_dados_agenda, gerar_horarios, tipo_do_profissional
from app.agendamento.models import STATUS_ATIVOS, Consulta, HistoricoStatus
from app.agendamento.schemas import MarcarIn
from app.auditoria.service import registrar as registrar_auditoria
from app.auth.models import Usuario
from app.auth.service import somente_digitos
from app.avaliacoes.models import Avaliacao
from app.clinicas.models import Profissional
from app.convenios.models import Carteirinha, Pagamento, convenio_unidade, profissional_convenio
from app.core.erros import Conflito, NaoEncontrado, Proibido, RegraViolada
from app.core.tempo import FUSO_LOCAL, agora_utc
from app.notificacoes.service import (
    notificar_consulta_cancelada_clinica,
    notificar_consulta_marcada,
    notificar_consulta_remarcada,
)
from app.repasses import service as repasses_service

MAX_FUTURAS_MARCADAS = 3
MAX_REMARCACOES = 2
ANTECEDENCIA_CANCELAMENTO = timedelta(hours=24)
JANELA_FALTAS = timedelta(days=90)
FALTAS_PARA_BLOQUEIO = 3
DURACAO_BLOQUEIO_WEB = timedelta(days=30)
MSG_INDISPONIVEL = "Horário não está mais disponível."
EQUIPE = ("recepcao", "admin")

# constraints violadas em corridas conhecidas; as de oferta são tratadas em espera/service.py
CONSTRAINT_CONSULTA_ATIVA = "uq_consultas_profissional_inicio_ativa"
CONSTRAINT_SALA_INICIO = "uq_consultas_sala_inicio_ativa"
CONSTRAINT_OFERTA_PENDENTE_INICIO = "uq_ofertas_pendentes_inicio"
CONSTRAINT_OFERTA_INSCRICAO_VAGA = "uq_ofertas_inscricao_vaga"


def _nome_constraint(exc: IntegrityError) -> str | None:
    """Nome da constraint violada, quando o driver informa (psycopg: exc.orig.diag)."""
    diag = getattr(getattr(exc, "orig", None), "diag", None)
    nome = getattr(diag, "constraint_name", None) if diag is not None else None
    if nome:
        return nome
    busca = re.search(r'"(uq_[a-z_]+)"', str(getattr(exc, "orig", exc)))
    return busca.group(1) if busca else None

# transições permitidas: status atual -> próximos possíveis
TRANSICOES: dict[str, set[str]] = {
    "marcada": {"confirmada", "cancelada_paciente", "cancelada_clinica", "faltou"},
    "confirmada": {"em_atendimento", "cancelada_clinica"},
    "em_atendimento": {"realizada"},
    "realizada": set(),
    "cancelada_paciente": set(),
    "cancelada_clinica": set(),
    "faltou": set(),
}


def mudar_status(db: Session, consulta: Consulta, novo: str, autor: Usuario) -> None:
    if novo not in TRANSICOES.get(consulta.status, set()):
        raise RegraViolada(f"Não é possível mudar a consulta de '{consulta.status}' para '{novo}'.")
    db.add(HistoricoStatus(consulta_id=consulta.id, de_status=consulta.status, para_status=novo,
                           usuario_id=autor.id, em=agora_utc()))
    consulta.status = novo


def obter_consulta(db: Session, consulta_id: int, usuario: Usuario) -> Consulta:
    consulta = db.get(Consulta, consulta_id)
    if consulta is None:
        raise NaoEncontrado("Consulta não encontrada.")
    permitido = (
        usuario.perfil in EQUIPE
        or consulta.paciente_id == usuario.id
        or (usuario.perfil == "profissional" and consulta.profissional.usuario_id == usuario.id)
    )
    if not permitido:
        raise NaoEncontrado("Consulta não encontrada.")
    return consulta


def obter_para_transicao(db: Session, consulta_id: int) -> Consulta:
    """Consulta com SELECT ... FOR UPDATE OF consultas: serializa pedidos simultâneos e
    garante a leitura do estado atual após o lock.

    Dois pedidos concorrentes para a mesma consulta são serializados; o segundo lê o
    status já atualizado e é recusado (RegraViolada → 422). O `of=Consulta` evita o erro
    do PostgreSQL com os joins eager (lazy="joined") e o `populate_existing` descarta o
    estado antigo do identity map, impedindo transição baseada em leitura obsoleta.
    """
    consulta = db.scalar(
        select(Consulta)
        .where(Consulta.id == consulta_id)
        .with_for_update(of=Consulta)
        .execution_options(populate_existing=True)
    )
    if consulta is None:
        raise NaoEncontrado("Consulta não encontrada.")
    return consulta


# ---------- regras do paciente ----------

def bloqueado_na_web_ate(db: Session, paciente_id: int) -> datetime | None:
    """3 faltas dentro de 90 dias bloqueiam a marcação pela web por 30 dias após a 3ª."""
    agora = agora_utc()
    faltas = list(
        db.scalars(
            select(Consulta.inicio)
            .where(Consulta.paciente_id == paciente_id, Consulta.status == "faltou",
                   Consulta.inicio >= agora - JANELA_FALTAS - DURACAO_BLOQUEIO_WEB)
            .order_by(Consulta.inicio)
        )
    )
    ate = None
    for i in range(FALTAS_PARA_BLOQUEIO - 1, len(faltas)):
        if faltas[i] - faltas[i - FALTAS_PARA_BLOQUEIO + 1] <= JANELA_FALTAS:
            ate = faltas[i] + DURACAO_BLOQUEIO_WEB
    return ate if ate and ate > agora else None


def _validar_paciente(db: Session, paciente: Usuario, inicio: datetime, fim: datetime, pela_web: bool) -> None:
    if pela_web:
        ate = bloqueado_na_web_ate(db, paciente.id)
        if ate:
            raise RegraViolada(
                f"Por causa de 3 faltas, a marcação pela web está suspensa até {ate.astimezone(FUSO_LOCAL):%d/%m/%Y}. "
                "Procure a recepção."
            )
    sobreposta = db.scalar(
        select(Consulta.id).where(
            Consulta.paciente_id == paciente.id, Consulta.status.in_(STATUS_ATIVOS),
            Consulta.inicio < fim, Consulta.fim > inicio,
        )
    )
    if sobreposta:
        raise RegraViolada("Você já tem uma consulta neste horário.")
    futuras = db.scalar(
        select(func.count()).select_from(Consulta).where(
            Consulta.paciente_id == paciente.id, Consulta.status == "marcada", Consulta.inicio > agora_utc()
        )
    )
    if futuras >= MAX_FUTURAS_MARCADAS:
        raise RegraViolada("Limite de 3 consultas futuras marcadas atingido.")


def _horario_livre(db: Session, profissional: Profissional, duracao_min: int, inicio: datetime, unidade_id: int) -> bool:
    dia = inicio.astimezone(FUSO_LOCAL).date()
    dados = carregar_dados_agenda(db, [profissional.id], dia, dia)[profissional.id]
    alvo = inicio.astimezone(timezone.utc)
    return any(
        h.inicio == alvo and h.unidade_id == unidade_id
        for h in gerar_horarios(dados, duracao_min, dia, dia, agora_utc())
    )


def _carteirinha_valida(db: Session, paciente: Usuario, carteirinha_id: int | None, inicio: datetime,
                        profissional: Profissional, unidade_id: int) -> Carteirinha:
    """RN4: cada incompatibilidade devolve 422 com o motivo específico."""
    if carteirinha_id is None:
        raise RegraViolada("Escolha a carteirinha do convênio para marcar esta consulta.")
    carteirinha = db.get(Carteirinha, carteirinha_id)
    if carteirinha is None or carteirinha.paciente_id != paciente.id:
        raise RegraViolada("Carteirinha não encontrada para este paciente.")
    if not carteirinha.ativa:
        raise RegraViolada("Esta carteirinha está desativada. Reative ou use outra.")
    dia = inicio.astimezone(FUSO_LOCAL).date()
    if carteirinha.validade < dia:
        raise RegraViolada("Carteirinha vencida: a validade precisa cobrir a data da consulta.")
    if not carteirinha.convenio.ativo:
        raise RegraViolada(f"O convênio {carteirinha.convenio.nome} não está mais ativo.")
    if not carteirinha.plano.ativo:
        raise RegraViolada(f"O plano {carteirinha.plano.nome} não está mais ativo.")
    if not db.scalar(select(profissional_convenio.c.convenio_id).where(
        profissional_convenio.c.profissional_id == profissional.id,
        profissional_convenio.c.convenio_id == carteirinha.convenio_id,
    )):
        raise RegraViolada(f"{profissional.nome} não atende pelo convênio {carteirinha.convenio.nome}.")
    if not db.scalar(select(convenio_unidade.c.convenio_id).where(
        convenio_unidade.c.convenio_id == carteirinha.convenio_id,
        convenio_unidade.c.unidade_id == unidade_id,
    )):
        raise RegraViolada("Esta unidade não atende pelo convênio da carteirinha.")
    return carteirinha


def _dados_pagamento(detalhe: str | None, cartao_final: str | None, reaprovar_cartao: bool = False) -> dict:
    """RN6/RN7/RN8/RN9: valida a forma do pagamento particular; nunca armazena número de cartão."""
    forma = detalhe or "dinheiro"
    if forma not in ("cartao", "pix", "dinheiro"):
        raise RegraViolada("Forma de pagamento inválida. Use cartao, pix ou dinheiro.")
    if forma == "cartao":
        if not reaprovar_cartao:
            if cartao_final is None or not re.fullmatch(r"\d{4}", cartao_final):
                raise RegraViolada("Informe os 4 últimos dígitos do cartão.")
            if cartao_final == "0000":
                raise RegraViolada("Cartão recusado. Use outra forma de pagamento.")
        return {"forma": forma, "status": "pago"}
    return {"forma": forma, "status": "pendente"}


def _codigo_pix(consulta_id: int) -> str:
    """Código Pix fictício e determinístico (não há cobrança real)."""
    return f"00020126marcaconsulta-consulta-{consulta_id:06d}5204000053039865802BR"


def _criar(db: Session, autor: Usuario, paciente: Usuario, dados: MarcarIn, remarcacoes: int = 0,
           origem_id: int | None = None, oferta_id: int | None = None, reaprovar_cartao: bool = False) -> Consulta:
    """Valida e insere sem commit. O lock no profissional serializa pedidos simultâneos.
    `oferta_id` identifica a oferta de lista de espera sendo consumida, para não
    invalidá-la quando o agendamento ocupar o intervalo."""
    profissional = db.scalar(
        select(Profissional).where(Profissional.id == dados.profissional_id).with_for_update()
    )
    if profissional is None or not profissional.ativo:
        raise NaoEncontrado("Profissional não encontrado.")
    tipo = tipo_do_profissional(db, profissional, dados.tipo_consulta_id)
    inicio = dados.inicio
    if inicio.tzinfo is None:
        raise RegraViolada("Informe o horário com fuso (ISO 8601).")
    fim = inicio + timedelta(minutes=tipo.duracao_min)
    if not _horario_livre(db, profissional, tipo.duracao_min, inicio, dados.unidade_id):
        raise Conflito(MSG_INDISPONIVEL)
    _validar_paciente(db, paciente, inicio, fim, pela_web=autor.perfil == "paciente")
    carteirinha = None
    dados_pagamento = None
    if dados.forma_pagamento == "convenio":
        carteirinha = _carteirinha_valida(db, paciente, dados.carteirinha_id, inicio, profissional, dados.unidade_id)
        preco = 0  # RN5: convênio não cobra do paciente
    elif dados.forma_pagamento == "particular":
        preco = tipo.preco_centavos  # RN5: valor vem sempre do backend
        dados_pagamento = _dados_pagamento(dados.detalhe_pagamento, dados.cartao_final, reaprovar_cartao)
    else:
        raise RegraViolada("Forma de pagamento inválida. Use particular ou convenio.")
    # salas: seleção e reserva na mesma transação, sob o lock da unidade (RN3.2 da spec
    # de salas); o lock vem ANTES do INSERT da consulta (ver alocar). None preserva o
    # fluxo atual quando a unidade não tem salas cadastradas.
    from app.salas import service as salas

    sala_id = salas.alocar(db, unidade_id=dados.unidade_id, inicio=inicio, fim=fim)
    consulta = Consulta(
        paciente_id=paciente.id, profissional_id=profissional.id, unidade_id=dados.unidade_id,
        tipo_consulta_id=tipo.id, inicio=inicio, fim=fim, status="marcada",
        forma_pagamento=dados.forma_pagamento, preco_centavos=preco,
        carteirinha_id=carteirinha.id if carteirinha is not None else None,
        remarcacoes=remarcacoes, consulta_origem_id=origem_id, criado_por_id=autor.id,
        sala_id=sala_id,
    )
    db.add(consulta)
    db.flush()
    if sala_id is not None:
        salas.registrar_alocacao(db, consulta=consulta, usuario=autor)
    if dados_pagamento is not None:
        db.add(Pagamento(
            consulta_id=consulta.id, forma=dados_pagamento["forma"], status=dados_pagamento["status"],
            valor_centavos=preco, codigo_pix=_codigo_pix(consulta.id) if dados_pagamento["forma"] == "pix" else None,
            pago_em=agora_utc() if dados_pagamento["status"] == "pago" else None,
        ))
    # lista de espera: o intervalo recém-ocupado invalida convites pendentes sobrepostos
    from app.espera import service as espera

    espera.invalidar_ofertas_sobrepostas(db, profissional.id, inicio, fim, exceto_oferta_id=oferta_id)
    db.add(HistoricoStatus(consulta_id=consulta.id, de_status=None, para_status="marcada",
                           usuario_id=autor.id, em=agora_utc()))
    return consulta


def _paciente_alvo(db: Session, autor: Usuario, paciente_id: int | None) -> Usuario:
    if autor.perfil == "paciente":
        return autor
    if autor.perfil not in EQUIPE:
        raise Proibido("Seu perfil não pode marcar consultas.")
    if paciente_id is None:
        raise RegraViolada("Informe o paciente.")
    paciente = db.get(Usuario, paciente_id)
    if paciente is None or paciente.perfil != "paciente" or not paciente.ativo:
        raise NaoEncontrado("Paciente não encontrado.")
    return paciente


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:  # rede de segurança: índices únicos parciais
        db.rollback()
        # apenas os conflitos esperados de agendamento/sala viram 409; duplicidades de
        # oferta são tratadas em savepoint (espera/service.py) e erros inesperados não
        # são mascarados
        if _nome_constraint(exc) == CONSTRAINT_CONSULTA_ATIVA:
            raise Conflito(MSG_INDISPONIVEL) from exc
        if _nome_constraint(exc) == CONSTRAINT_SALA_INICIO:
            from app.salas import service as salas

            raise Conflito(salas.MSG_SEM_SALA) from exc
        raise


def marcar(db: Session, autor: Usuario, dados: MarcarIn) -> Consulta:
    paciente = _paciente_alvo(db, autor, dados.paciente_id)
    try:
        consulta = _criar(db, autor, paciente, dados)
        notificar_consulta_marcada(db, paciente, consulta)
    except Exception:
        db.rollback()
        raise
    _commit(db)
    return consulta


# ---------- cancelar e remarcar ----------

def pode_cancelar(consulta: Consulta, usuario: Usuario) -> bool:
    if consulta.status not in ("marcada", "confirmada"):
        return False
    if usuario.perfil in EQUIPE:
        return True
    return (
        usuario.id == consulta.paciente_id
        and consulta.status == "marcada"
        and consulta.inicio - agora_utc() >= ANTECEDENCIA_CANCELAMENTO
    )


def pode_remarcar(consulta: Consulta, usuario: Usuario) -> bool:
    return pode_cancelar(consulta, usuario) and consulta.remarcacoes < MAX_REMARCACOES


def _estornar_pagamento(db: Session, consulta: Consulta, motivo: str) -> None:
    """RN10: qualquer cancelamento (paciente > 24 h ou clínica) estorna o pagamento.

    Operação automática: o registro de auditoria tem responsável "sistema".
    """
    pagamento = consulta.pagamento
    if pagamento is not None and pagamento.status != "estornado":
        pagamento.status = "estornado"
        pagamento.estornado_em = agora_utc()
        registrar_auditoria(
            db, acao="pagamento.estornar", entidade="pagamento", entidade_id=pagamento.id,
            unidade_id=consulta.unidade_id, usuario=None,
            detalhes={"consulta_id": consulta.id, "forma": pagamento.forma,
                      "valor_centavos": pagamento.valor_centavos, "motivo": motivo},
        )
        repasses_service.tratar_estorno(db, consulta, motivo)  # RE1/RE2 de repasses


def _cancelar_sem_commit(
    db: Session, consulta: Consulta, autor: Usuario,
    *, auditar_cancelamento: bool = True, motivo_estorno: str = "cancelamento",
) -> None:
    if consulta.status not in ("marcada", "confirmada"):
        raise RegraViolada(f"Não é possível cancelar uma consulta com status '{consulta.status}'.")
    if autor.perfil in EQUIPE:
        mudar_status(db, consulta, "cancelada_clinica", autor)
    else:
        if autor.id != consulta.paciente_id:
            raise NaoEncontrado("Consulta não encontrada.")
        if consulta.inicio - agora_utc() < ANTECEDENCIA_CANCELAMENTO:
            raise RegraViolada("Faltam menos de 24 horas: só a recepção pode cancelar ou remarcar.")
        mudar_status(db, consulta, "cancelada_paciente", autor)
    _estornar_pagamento(db, consulta, motivo_estorno)
    # salas: libera a sala na mesma transação (RN4.1); sala_id permanece como histórico
    from app.salas import service as salas

    salas.liberar(db, consulta=consulta, usuario=autor, motivo=motivo_estorno)
    if auditar_cancelamento:
        registrar_auditoria(
            db, acao="consulta.cancelar", entidade="consulta", entidade_id=consulta.id,
            unidade_id=consulta.unidade_id, usuario=autor,
            detalhes={"novo_status": consulta.status, "paciente_id": consulta.paciente_id,
                      "profissional_id": consulta.profissional_id, "inicio": consulta.inicio.isoformat()},
        )


def cancelar(db: Session, consulta: Consulta, autor: Usuario) -> Consulta:
    # lista de espera: expira ofertas vencidas antes de qualquer escrita nesta sessão
    from app.espera import service as espera

    espera.processar(db)
    # ordem única de locks (M1): primeiro a linha da consulta, com releitura do estado
    # sob o lock; o flush do UPDATE vem antes do lock do profissional. O perdedor de uma
    # corrida enxerga o estado novo e recebe conflito controlado (RegraViolada → 422).
    alvo = obter_para_transicao(db, consulta.id)
    _cancelar_sem_commit(db, alvo, autor)
    db.flush()  # envia o UPDATE da consulta antes de bloquear o profissional
    if autor.perfil in EQUIPE:
        paciente = db.get(Usuario, alvo.paciente_id)
        notificar_consulta_cancelada_clinica(db, paciente, alvo)
    espera.liberar_vaga(db, alvo)  # na mesma transação: vaga vira oportunidade
    _commit(db)
    return alvo


def remarcar(db: Session, consulta: Consulta, autor: Usuario, inicio: datetime, unidade_id: int | None) -> Consulta:
    """Cancela a original e marca a nova numa transação: se a nova falhar, nada muda."""
    # lista de espera: expira ofertas vencidas antes de qualquer escrita nesta sessão
    from app.espera import service as espera

    espera.processar(db)
    # mesma ordem de locks do cancelar (M1): linha da consulta primeiro, com releitura
    # do estado; o perdedor de uma corrida recebe conflito controlado, nunca deadlock.
    alvo = obter_para_transicao(db, consulta.id)
    if alvo.remarcacoes >= MAX_REMARCACOES:
        raise RegraViolada("Esta consulta já foi remarcada 2 vezes.")
    paciente = db.get(Usuario, alvo.paciente_id)
    # RN10: a remarcação estorna a original e o novo pagamento herda a forma
    forma_herdada = alvo.pagamento.forma if alvo.pagamento is not None else "dinheiro"
    dados = MarcarIn(profissional_id=alvo.profissional_id, unidade_id=unidade_id or alvo.unidade_id,
                     tipo_consulta_id=alvo.tipo_consulta_id, inicio=inicio,
                     forma_pagamento=alvo.forma_pagamento, paciente_id=paciente.id,
                     detalhe_pagamento=forma_herdada if alvo.forma_pagamento == "particular" else None,
                     cartao_final=None, carteirinha_id=alvo.carteirinha_id)
    try:
        _cancelar_sem_commit(db, alvo, autor, auditar_cancelamento=False, motivo_estorno="remarcacao")
        db.flush()  # lock da consulta na ordem correta, antes do profissional
        espera.liberar_vaga(db, alvo)  # horário antigo vira oportunidade
        nova = _criar(db, autor, paciente, dados, remarcacoes=alvo.remarcacoes + 1, origem_id=alvo.id,
                      reaprovar_cartao=forma_herdada == "cartao")
        registrar_auditoria(
            db, acao="consulta.remarcar", entidade="consulta", entidade_id=alvo.id,
            unidade_id=alvo.unidade_id, usuario=autor,
            detalhes={"nova_consulta_id": nova.id, "novo_inicio": nova.inicio.isoformat(),
                      "nova_unidade_id": nova.unidade_id, "paciente_id": alvo.paciente_id,
                      "profissional_id": alvo.profissional_id},
        )
        notificar_consulta_remarcada(db, paciente, alvo, nova)
    except Exception:
        db.rollback()
        raise
    _commit(db)
    return nova


# ---------- consultas ----------

MOTIVOS_SEM_CONFIRMACAO = {
    "confirmada": "O check-in desta consulta já foi feito.",
    "em_atendimento": "Esta consulta já está em atendimento.",
    "realizada": "Esta consulta já foi realizada.",
    "cancelada_paciente": "Esta consulta foi cancelada.",
    "cancelada_clinica": "Esta consulta foi cancelada.",
    "faltou": "Esta consulta está registrada como falta.",
}


def confirmar_presenca(db: Session, consulta_id: int, paciente: Usuario) -> Consulta:
    """RSVP do paciente (SPEC/2026-11-28-lembretes-e-confirmacao.md): grava confirmacao_em sem mudar o status.

    Só o dono da consulta (sessão autenticada) confirma; idempotente: confirmar de novo é
    sucesso sem efeito colateral. Não altera o fluxo de check-in da unidade.
    """
    consulta = db.get(Consulta, consulta_id)
    if consulta is None or consulta.paciente_id != paciente.id:
        raise NaoEncontrado("Consulta não encontrada.")
    if consulta.confirmacao_em is not None:
        return consulta  # RC4: já confirmada, nada muda
    if consulta.status != "marcada":
        raise RegraViolada(MOTIVOS_SEM_CONFIRMACAO.get(consulta.status, "Esta consulta não aceita confirmação."))
    consulta.confirmacao_em = agora_utc()
    db.commit()
    return consulta

def com_permissoes(consulta: Consulta, usuario: Usuario, avaliada: bool = False) -> dict:
    dados = {c: getattr(consulta, c) for c in (
        "id", "inicio", "fim", "status", "forma_pagamento", "preco_centavos", "remarcacoes",
        "paciente", "profissional", "unidade", "tipo_consulta", "pagamento", "carteirinha",
        "confirmacao_em", "sala",
    )}
    # senha de atendimento gerada no check-in (SPEC/2026-11-28-painel-de-chamadas.md):
    # visível apenas para o dono da consulta; o restante da equipe usa o painel coletivo
    dados["senha_atendimento"] = (
        consulta.senha.senha
        if consulta.senha is not None and consulta.paciente_id == usuario.id
        else None
    )
    # indicador da anamnese (SPEC/2026-11-29-anamnese-pre-consulta.md): metadados somente
    # para o paciente da consulta e o profissional responsável; recepção/admin, sempre nulo
    from app.anamnese import service as anamnese

    dados["anamnese"] = anamnese.indicador(object_session(consulta), consulta, usuario)
    return {**dados, "pode_cancelar": pode_cancelar(consulta, usuario),
            "pode_remarcar": pode_remarcar(consulta, usuario), "avaliada": avaliada}


def minhas(db: Session, paciente: Usuario) -> dict:
    agora = agora_utc()
    consultas = list(db.scalars(select(Consulta).where(Consulta.paciente_id == paciente.id)))
    ids = [c.id for c in consultas]
    avaliadas = (
        set(db.scalars(select(Avaliacao.consulta_id).where(Avaliacao.consulta_id.in_(ids))))
        if ids else set()
    )
    proximas = sorted((c for c in consultas if c.fim > agora), key=lambda c: c.inicio)
    passadas = sorted((c for c in consultas if c.fim <= agora), key=lambda c: c.inicio, reverse=True)
    return {
        "proximas": [com_permissoes(c, paciente, avaliada=c.id in avaliadas) for c in proximas],
        "passadas": [com_permissoes(c, paciente, avaliada=c.id in avaliadas) for c in passadas],
    }


def historico(db: Session, consulta: Consulta) -> list[HistoricoStatus]:
    return list(db.scalars(
        select(HistoricoStatus).where(HistoricoStatus.consulta_id == consulta.id).order_by(HistoricoStatus.id)
    ))


def agenda_profissional(db: Session, profissional_id: int, de: datetime, ate: datetime) -> list[Consulta]:
    return list(db.scalars(
        select(Consulta)
        .where(Consulta.profissional_id == profissional_id, Consulta.inicio >= de, Consulta.inicio < ate)
        .order_by(Consulta.inicio)
    ))


def buscar_pacientes(db: Session, q: str) -> list[Usuario]:
    texto = q.strip()
    if len(texto) < 2:
        return []
    filtros = [func.lower(Usuario.nome).contains(texto.lower()), Usuario.email.contains(texto.lower())]
    if somente_digitos(texto):
        filtros.append(Usuario.cpf.contains(somente_digitos(texto)))
    return list(db.scalars(
        select(Usuario).where(Usuario.perfil == "paciente", Usuario.ativo.is_(True), or_(*filtros))
        .order_by(Usuario.nome).limit(20)
    ))


# ---------- exportação iCal (RFC 5545) ----------

STATUS_EXPORTAVEIS = ("marcada", "confirmada")
PRODID = "-//MarcaConsulta//Consultas//PT-BR"
# identificação canônica do projeto para os UIDs (RFC 4122: namespace é um UUID fixo)
NAMESPACE_MARCACONSULTA = UUID("4c7f9f6d-2e1b-4a3c-8d5e-9f0a1b2c3d4e")


def consultas_exportaveis(db: Session, paciente: Usuario) -> list[Consulta]:
    """RN02/RN03/RN04: consultas futuras do paciente, marcadas/confirmadas, por início."""
    return list(db.scalars(
        select(Consulta)
        .where(Consulta.paciente_id == paciente.id,
               Consulta.status.in_(STATUS_EXPORTAVEIS),
               Consulta.inicio > agora_utc())
        .order_by(Consulta.inicio)
    ))


def _uid_consulta(consulta: Consulta) -> str:
    """UID determinístico e estável por consulta (UUID5 no namespace do projeto)."""
    return str(uuid5(NAMESPACE_MARCACONSULTA, f"consulta:{consulta.id}"))


def _texto_ical(texto: str) -> str:
    """Escapa texto conforme a RFC 5545 (barra, ponto-e-vírgula, vírgula e quebras)."""
    return (texto.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n").replace("\r", "\\n"))


def _dobrar_linha(linha: str) -> str:
    """Dobra a linha em até 75 octetos, sem partir caractere multibyte (UTF-8)."""
    partes, atual = [], ""
    for ch in linha:
        if len((atual + ch).encode("utf-8")) > 75:
            partes.append(atual)
            atual = " "
        atual += ch
    partes.append(atual)
    return "\r\n".join(partes)


def _utc_z(dt: datetime) -> str:
    """Timestamp UTC no formato iCalendar (sufixo Z); exige datetime com fuso."""
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise RegraViolada("Horário da consulta sem fuso horário.")
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def gerar_ical(consultas: list[Consulta]) -> str:
    """Gera um VCALENDAR válido (RFC 5545) com um VEVENT por consulta."""
    linhas = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
    ]
    agora = agora_utc()
    for c in consultas:
        linhas += [
            "BEGIN:VEVENT",
            f"UID:{_uid_consulta(c)}",
            f"DTSTAMP:{_utc_z(agora)}",
            f"DTSTART:{_utc_z(c.inicio)}",
            f"DTEND:{_utc_z(c.fim)}",
            "SUMMARY:Consulta médica",
            f"DESCRIPTION:Profissional: {_texto_ical(c.profissional.nome)}\\nUnidade: {_texto_ical(c.unidade.nome)}",
        ]
        if c.unidade.endereco:
            linhas.append(f"LOCATION:{_texto_ical(f'{c.unidade.nome} — {c.unidade.endereco}')}")
        linhas.append("END:VEVENT")
    linhas.append("END:VCALENDAR")
    return "\r\n".join(_dobrar_linha(linha) for linha in linhas) + "\r\n"

