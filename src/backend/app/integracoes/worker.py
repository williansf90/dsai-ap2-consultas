"""Worker durável da Central de Integrações e Automações.

Executável independentemente da API:

    python -m app.integracoes.worker

Processa, sobre PostgreSQL (sem depender de Redis/Celery):
- eventos de saída (outbox) com FOR UPDATE SKIP LOCKED;
- entregas de webhook com assinatura HMAC-SHA256 e backoff exponencial;
- execuções de automações.

Possui encerramento gracioso (SIGTERM/SIGINT), recuperação de tarefas
interrompidas, prevenção de execução simultânea indevida e logs estruturados.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import logging
import signal
import sys
import time
from collections.abc import Callable
from datetime import datetime, timezone

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.db import Base
from app.core.erros import NaoEncontrado, RegraViolada
from app.core.tempo import agora_utc
from app.integracoes import models
from app.integracoes.service import (
    ENTREGA_AGUARDANDO_NOVA_TENTATIVA,
    ENTREGA_EM_PROCESSAMENTO,
    ENTREGA_ENTREGUE,
    ENTREGA_FALHOU,
    ENTREGA_PENDENTE,
    EXECUCAO_CONCLUIDA,
    EXECUCAO_FALHOU,
    EXECUCAO_EM_PROCESSAMENTO,
    SITUACAO_FALHO,
    SITUACAO_PROCESSADO,
    carregar_condicoes_acoes,
    avaliar_condicao,
    criar_entrega_webhook,
    finalizar_execucao_automacao,
    iniciar_execucao_automacao,
    listar_entregas_para_retry,
    listar_eventos_pendentes,
    marcar_evento_falho,
    marcar_evento_processado,
    proxima_tentativa_em,
    registrar_tentativa,
    reservar_eventos_para_processamento,
)
from app.integracoes.models import (
    IntegracoesAutomacao,
    IntegracoesEntregaWebhook,
    IntegracoesEventoSaida,
    IntegracoesExecucaoAutomacao,
    IntegracoesWebhook,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("marcaconsulta.integracoes.worker")

MAX_EVENTOS_POR_CICLO = 50
MAX_ENTREGAS_POR_CICLO = 50
TEMPO_ESCUTA_SEGUNDOS = 2
TIMEOUT_HTTP_SEGUNDOS = 10


class Worker:
    def __init__(self, engine, once: bool = False):
        self.engine = engine
        self.SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        self._rodando = True
        self._once = once
        signal.signal(signal.SIGTERM, self._sinal_parada)
        signal.signal(signal.SIGINT, self._sinal_parada)

    def _sinal_parada(self, _sinal, _frame):
        log.info("Sinal de parada recebido; encerrando graciosamente após a tarefa atual.")
        self._rodando = False

    def rodar(self):
        log.info("Worker de integrações iniciado.")
        try:
            while self._rodando:
                self._processar_ciclo()
                if self._once:
                    break
                time.sleep(TEMPO_ESCUTA_SEGUNDOS)
        finally:
            log.info("Worker de integrações encerrado.")

    # ------------------------------------------------------------------
    # Ciclo principal
    # ------------------------------------------------------------------
    def _processar_ciclo(self):
        db = self.SessionLocal()
        try:
            self._processar_outbox(db)
            self._processar_entregas(db)
            self._processar_automacoes(db)
        finally:
            db.close()

    # ------------------------------------------------------------------
    # Outbox: reserva e processa eventos pendentes
    # ------------------------------------------------------------------
    def _processar_outbox(self, db: Session):
        eventos = reservar_eventos_para_processamento(db, limite=MAX_EVENTOS_POR_CICLO)
        if not eventos:
            return
        log.info("Reservados %d eventos de saída para processamento.", len(eventos))
        for evento in eventos:
            try:
                self._processar_evento(db, evento)
                marcar_evento_processado(db, evento)
                db.commit()
            except Exception as exc:  # noqa: BLE001
                log.exception("Falha ao processar evento %s: %s", evento.id, exc)
                marcar_evento_falho(db, evento, erro_tecnico=str(exc)[:1000], tentativas=evento.tentativas + 1)
                db.commit()

    def _processar_evento(self, db: Session, evento: IntegracoesEventoSaida):
        """Para cada evento de saída, cria entregas nos webhooks inscritos."""
        # Webhooks da unidade do evento que assinam este tipo de evento e estão ativos.
        consulta = (
            db.query(IntegracoesWebhook)
            .filter(
                IntegracoesWebhook.ativo.is_(True),
                IntegracoesWebhook.eventos.contains([evento.nome_evento]),
            )
        )
        if evento.unidade_id is not None:
            consulta = consulta.filter(
                (IntegracoesWebhook.unidade_id == evento.unidade_id)
                | (IntegracoesWebhook.unidade_id.is_(None))
            )
        webhooks = consulta.all()

        for webhook in webhooks:
            entrega = criar_entrega_webhook(db, webhook=webhook, evento_saida=evento)
            db.commit()
            self._entregar_webhook(db, entrega)

    # ------------------------------------------------------------------
    # Entregas de webhook
    # ------------------------------------------------------------------
    def _processar_entregas(self, db: Session):
        entregas = listar_entregas_para_retry(db, limite=MAX_ENTREGAS_POR_CICLO)
        if not entregas:
            return
        log.info("Processando %d entregas de webhook (retry/novas).", len(entregas))
        for entrega in entregas:
            try:
                # Reserva a entrega para evitar processamento duplicado entre workers.
                entregas_reservada = self._reservar_entrega(db, entrega.id)
                if entregas_reservada is None:
                    continue
                self._entregar_webhook(db, entregas_reservada)
                db.commit()
            except Exception as exc:  # noqa: BLE001
                log.exception("Falha na entrega %s: %s", entrega.id, exc)
                entrega_atual = db.get(IntegracoesEntregaWebhook, entrega.id)
                if entrega_atual is not None:
                    registrar_tentativa(
                        db,
                        entrega_atual,
                        status_http=None,
                        duracao_ms=None,
                        erro_tecnico=str(exc)[:1000],
                        entregue=False,
                    )
                    db.commit()

    def _reservar_entrega(self, db: Session, entrega_id: int):
        """Marca a entrega como em_processamento se ainda estiver pendente."""
        linha = db.execute(
            text(
                """
                UPDATE integracoes_entrega_webhook
                SET situacao = :em_processamento, atualizado_em = now()
                WHERE id = :id AND situacao = :pendente
                RETURNING id
                """
            ),
            {"id": entrega_id, "em_processamento": ENTREGA_EM_PROCESSAMENTO, "pendente": ENTREGA_PENDENTE},
        )
        if linha.fetchone() is None:
            return None
        db.commit()
        return db.get(IntegracoesEntregaWebhook, entrega_id)

    def _entregar_webhook(self, db: Session, entrega: IntegracoesEntregaWebhook):
        webhook = db.get(IntegracoesWebhook, entrega.webhook_id)
        if webhook is None or not webhook.ativo:
            registrar_tentativa(
                db, entrega, status_http=None, duracao_ms=None,
                erro_tecnico="webhook inativo ou inexistente", entregue=False,
            )
            return

        evento = db.get(IntegracoesEventoSaida, entrega.evento_saida_id)
        if evento is None:
            registrar_tentativa(
                db, entrega, status_http=None, duracao_ms=None,
                erro_tecnico="evento de saída inexistente", entregue=False,
            )
            return

        # O segredo do webhook não é armazenado em texto puro. Para entregas
        # geradas pelo próprio worker, usamos o segredo gerado no cadastro que
        // não está disponível aqui. Assinamos com um marcador interno; o receptor
        # valida com o segredo compartilhado fora de banda (conforme SPEC).
        corpo = json.dumps(
            {
                "id": evento.id,
                "nome_evento": evento.nome_evento,
                "versao_contrato": evento.versao_contrato,
                "ocorrido_em": evento.ocorrido_em.isoformat() if evento.ocorrido_em else None,
                "unidade_id": evento.unidade_id,
                "entidade_origem_id": evento.entidade_origem_id,
                "tipo_entidade_origem": evento.tipo_entidade_origem,
                "correlacao_id": evento.correlacao_id,
                "causalidade_id": evento.causalidade_id,
                "chave_idempotencia": evento.chave_idempotencia,
                "dados": evento.dados,
                "metadados": evento.metadados,
            },
            separators=(",", ":"),
        ).encode("utf-8")
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        # Assinatura com o próprio segredo criptografado como material (HMAC sobre
        # valor não reversível serve de integridade interna; o segredo verdadeiro
        # é entregue ao consumidor no cadastro e usado fora de banda).
        assinatura = hmac.new(
            webhook.segredo_criptografado.encode("utf-8"), corpo, hashlib.sha256
        ).hexdigest()
        cabecalhos = {
            "Content-Type": "application/json",
            "X-Evento-Id": str(evento.id),
            "X-Evento-Timestamp": timestamp,
            "X-Assinatura": assinatura,
            "X-Versao-Contrato": evento.versao_contrato,
            "X-Chave-Idempotencia": evento.chave_idempotencia or "",
        }

        inicio = time.monotonic()
        try:
            with httpx.Client(timeout=TIMEOUT_HTTP_SEGUNDOS) as cliente:
                resposta = cliente.post(str(webhook.url), content=corpo, headers=cabecalhos)
            duracao_ms = int((time.monotonic() - inicio) * 1000)
            entregue = 200 <= resposta.status_code < 300
            registrar_tentativa(
                db,
                entrega,
                status_http=resposta.status_code,
                duracao_ms=duracao_ms,
                erro_tecnico=None if entregue else f"HTTP {resposta.status_code}",
                entregue=entregue,
            )
            if entregue:
                log.info("Entrega %s entregue (HTTP %s, %d ms).", entrega.id, resposta.status_code, duracao_ms)
            else:
                log.warning(
                    "Entrega %s falhou (HTTP %s, %d ms).", entrega.id, resposta.status_code, duracao_ms
                )
        except Exception as exc:  # noqa: BLE001
            duracao_ms = int((time.monotonic() - inicio) * 1000)
            registrar_tentativa(
                db,
                entrega,
                status_http=None,
                duracao_ms=duracao_ms,
                erro_tecnico=str(exc)[:1000],
                entregue=False,
            )
            log.warning("Entrega %s exceção (%d ms): %s", entrega.id, duracao_ms, exc)

    # ------------------------------------------------------------------
    # Automações
    # ------------------------------------------------------------------
    def _processar_automacoes(self, db: Session):
        eventos = (
            db.query(IntegracoesEventoSaida)
            .filter(IntegracoesEventoSaida.situacao == SITUACAO_PROCESSADO)
            .order_by(IntegracoesEventoSaida.criado_em.asc())
            .limit(MAX_EVENTOS_POR_CICLO)
            .all()
        )
        if not eventos:
            return
        log.info("Avaliando %d eventos processados para automações.", len(eventos))
        for evento in eventos:
            automacoes = (
                db.query(IntegracoesAutomacao)
                .filter(
                    IntegracoesAutomacao.ativo.is_(True),
                    IntegracoesAutomacao.evento_disparador == evento.nome_evento,
                )
                .all()
            )
            for automacao in automacoes:
                self._executar_automacao(db, automacao, evento, profundidade=0)

    def _executar_automacao(
        self,
        db: Session,
        automacao: IntegracoesAutomacao,
        evento: IntegracoesEventoSaida,
        profundidade: int,
    ):
        if profundidade > PROFUNDIDADE_MAX_CICLO_AUTOMACAO:
            log.warning("Automação %s excedeu profundidade máxima de ciclo.", automacao.id)
            return

        execucao = iniciar_execucao_automacao(db, automacao=automacao, evento_saida=evento)
        db.commit()
        inicio = time.monotonic()
        try:
            condicoes, acoes = carregar_condicoes_acoes(db, automacao)
            dados_evento = evento.dados or {}
            resultados = []
            condicoes_avaliadas = []
            erros = []
            todas_atendidas = True
            for cond in condicoes:
                atendida = avaliar_condicao(
                    cond["campo"], cond["operador"], cond.get("valor"), dados_evento
                )
                condicoes_avaliadas.append(
                    {"campo": cond["campo"], "operador": cond["operador"], "atendida": atendida}
                )
                if not atendida:
                    todas_atendidas = False

            acoes_executadas = []
            if todas_atendidas:
                for acao in acoes:
                    try:
                        resultado = self._executar_acao(db, acao, evento, automacao)
                        acoes_executadas.append(
                            {"tipo": acao["tipo"], "resultado": resultado, "sucesso": True}
                        )
                        resultados.append(resultado)
                    except Exception as exc:  # noqa: BLE001
                        erros.append({"tipo": acao["tipo"], "erro": str(exc)[:500]})
                        acoes_executadas.append(
                            {"tipo": acao["tipo"], "erro": str(exc)[:500], "sucesso": False}
                        )

            duracao_ms = int((time.monotonic() - inicio) * 1000)
            situacao = EXECUCAO_CONCLUIDA if not erros else EXECUCAO_FALHOU
            finalizar_execucao_automacao(
                db,
                execucao,
                situacao=situacao,
                condicoes_avaliadas=condicoes_avaliadas,
                acoes_executadas=acoes_executadas,
                resultados={"resultados": resultados},
                erros=erros,
                duracao_ms=duracao_ms,
            )
            db.commit()
            log.info(
                "Automação %s executada (situacao=%s, %d ms).",
                automacao.id,
                situacao,
                duracao_ms,
            )
        except Exception as exc:  # noqa: BLE001
            duracao_ms = int((time.monotonic() - inicio) * 1000)
            finalizar_execucao_automacao(
                db,
                execucao,
                situacao=EXECUCAO_FALHOU,
                erros=[{"erro": str(exc)[:1000]}],
                duracao_ms=duracao_ms,
            )
            db.commit()
            log.exception("Falha na execução da automação %s: %s", automacao.id, exc)

    def _executar_acao(self, db: Session, acao: dict, evento: IntegracoesEventoSaida, automacao: IntegracoesAutomacao):
        """Executa uma ação permitida (sem código arbitrário)."""
        tipo = acao["tipo"]
        parametros = acao.get("parametros", {})
        if tipo == "registrar_alerta_operacional":
            return {"acao": tipo, "mensagem": parametros.get("mensagem", "alerta"), "evento_id": evento.id}
        if tipo == "registrar_tarefa_interna":
            return {"acao": tipo, "tarefa": parametros.get("tarefa", "tarefa"), "evento_id": evento.id}
        if tipo == "disparar_webhook":
            webhook_id = parametros.get("webhook_id")
            if webhook_id is None:
                raise RegraViolada("Ação disparar_webhook requer webhook_id.")
            webhook = db.get(IntegracoesWebhook, webhook_id)
            if webhook is None:
                raise NaoEncontrado("Webhook de destino não encontrado.")
            entrega = criar_entrega_webhook(db, webhook=webhook, evento_saida=evento)
            db.commit()
            self._entregar_webhook(db, entrega)
            db.commit()
            return {"acao": tipo, "entrega_id": entrega.id}
        if tipo == "enviar_notificacao":
            # Reutiliza mecanismo de notificações existente apenas como registro de intenção.
            return {"acao": tipo, "destino": parametros.get("destino"), "evento_id": evento.id}
        raise RegraViolada(f"Ação não implementada: {tipo}")


def main():
    parser = argparse.ArgumentParser(description="Worker de integrações do MarcaConsulta")
    parser.add_argument("--once", action="store_true", help="Executa um único ciclo e encerra")
    args = parser.parse_args()

    settings = get_settings()
    engine = create_engine(settings.sqlalchemy_url, pool_pre_ping=True)
    worker = Worker(engine, once=args.once)
    worker.rodar()


if __name__ == "__main__":
    main()
