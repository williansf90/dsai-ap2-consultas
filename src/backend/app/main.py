from pathlib import Path

import logging
import re

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse

from app.agenda.router import publico as agenda_publico
from app.agenda.router import router as agenda_router
from app.anamnese.router import router as anamnese_router
from app.agendamento.router import router as agendamento_router
from app.atendimento.router import router as atendimento_router
from app.auditoria.router import router as auditoria_router
from app.auth.router import router as auth_router
from app.avaliacoes.router import publico as avaliacoes_publico
from app.avaliacoes.router import router as avaliacoes_router
from app.busca.router import router as busca_router
from app.clinicas.router import router as clinicas_router
from app.convenios.router import router as convenios_router
from app.core.erros import ErroDominio, tratar_erro_dominio
from app.documentos.router import router as documentos_router
from app.espera.router import router as espera_router
from app.estoque.router import router as estoque_router
from app.faturamento.router import router as faturamento_router
from app.termos_consentimento.router import router as termos_consentimento_router
from app.health.router import router as health_router
from app.integracoes.router import router as integracoes_router
from app.integracoes.router import router_v1 as integracoes_router_v1
from app.notificacoes.router import router as notificacoes_router
from app.painel.router import router as painel_router
from app.painel_profissional.router import router as painel_profissional_router
from app.prontuario.router import router as prontuario_router
from app.recorrencia.router import router as recorrencia_router
from app.relatorios.router import router as relatorios_router
from app.repasses.router import router as repasses_router
from app.salas.router import router as salas_router

ROUTERS = (
    health_router,
    auth_router,
    clinicas_router,
    convenios_router,
    documentos_router,
    agenda_router,
    agenda_publico,
    anamnese_router,
    busca_router,
    agendamento_router,
    atendimento_router,
    auditoria_router,
    notificacoes_router,
    integracoes_router,
    integracoes_router_v1,
    painel_router,
    avaliacoes_router,
    avaliacoes_publico,
    espera_router,
    estoque_router,
    faturamento_router,
    relatorios_router,
    painel_profissional_router,
    prontuario_router,
    repasses_router,
    salas_router,
    termos_consentimento_router,
)
# build do frontend copiado pelo Dockerfile
PASTA_ESTATICOS = Path(__file__).parent / "static"


def servir_frontend(app: FastAPI, pasta: Path) -> None:
    """Serve o build do React; qualquer rota fora de /api cai no index.html (SPA)."""
    raiz = pasta.resolve()

    @app.get("/{caminho:path}", include_in_schema=False)
    def frontend(caminho: str):
        if caminho == "api" or caminho.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "Rota não encontrada."})
        arquivo = (raiz / caminho).resolve()
        if caminho and arquivo.is_file() and arquivo.is_relative_to(raiz):
            return FileResponse(arquivo)
        return FileResponse(raiz / "index.html")


_TOKEN_PATH_RE = re.compile(
    r"^(/api/termos-consentimento/(?:aceitar|recusar)/)[^/]+(\?.*)?$"
)


class _TokenPathRedactFilter(logging.Filter):
    """Redige o token do caminho da URL nos access-logs do uvicorn para
    as rotas públicas de aceite/recusa, sem enfraquecer o log das demais rotas."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = getattr(record, "args", None)
        if isinstance(args, tuple) and len(args) == 5:
            client_addr, method, full_path, http_version, status_code = args
            if isinstance(full_path, str):
                m = _TOKEN_PATH_RE.match(full_path)
                if m:
                    record.args = (
                        client_addr,
                        method,
                        m.group(1) + "[TOKEN]" + (m.group(2) or ""),
                        http_version,
                        status_code,
                    )
        return True


def criar_app(pasta_estaticos: Path = PASTA_ESTATICOS) -> FastAPI:
    app = FastAPI(title="MarcaConsulta")
    app.add_exception_handler(ErroDominio, tratar_erro_dominio)
    for router in ROUTERS:
        app.include_router(router, prefix="/api")
    app.include_router(recorrencia_router, prefix="/api/recorrencia")
    if (pasta_estaticos / "index.html").is_file():
        servir_frontend(app, pasta_estaticos)

    # Redige o token da URL nos access-logs do uvicorn para as rotas
    # públicas de aceite/recusa (token como credencial de posse na URL).
    # Não enfraquece o log de nenhuma outra rota.
    logging.getLogger("uvicorn.access").addFilter(_TokenPathRedactFilter())

    return app


app = criar_app()
