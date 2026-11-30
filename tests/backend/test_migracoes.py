"""Migrações Alembic: a cadeia completa aplica do zero num banco temporário e reverte."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from apoio import (
    criar_consulta,
    criar_especialidade,
    criar_profissional,
    criar_unidade,
    criar_usuario,
    local,
)

RAIZ = Path(__file__).resolve().parents[2]
BACKEND = RAIZ / "src" / "backend"
BANCO_MIGRACAO = "marcaconsulta_migracao"
REVISAO_ANTERIOR = "c8aaa33475a5"
REVISAO_NOTIFICACOES = "b7e3f9a2d1c4"
REVISAO_ATENDIMENTO = "d4a8c1e6b3f2"
REVISAO_AVALIACOES = "f1e2d3c4b5a6"
REVISAO_ESPERA = "a9c8b7d6e5f4"
REVISAO_CONVENIOS = "a1b2c3d4e5f6"
REVISAO_AUDITORIA = "3a5b7c9d1e2f"
REVISAO_LEMBRETES = "b5c3a1d9e7f4"
REVISAO_REPASSES = "c4d5e6f7a8b9"
REVISAO_SALAS = "e7f5b1d2c3a4"
REVISAO_PAINEL = "f3a9c2b1d4e5"
REVISAO_ANAMNESE = "a2b7c4d9e1f5"
REVISAO_TERMOS_CONSENTIMENTO = "c3d4e5f6a7b8"
REVISAO_TERMOS_CONSENTIMENTO_ANTERIOR = "b8d2e6f0a1c3"
REVISAO_RECORRENCIA = "d9e8f7a6b5c4"

@pytest.fixture(scope="module")
def url_migracao():
    """Banco temporário, recriado do zero, separado do banco dos demais testes."""
    import pgserver

    servidor = pgserver.get_server(os.path.join(tempfile.gettempdir(), "marcaconsulta-pg"), cleanup_mode=None)
    servidor.psql(f"drop database if exists {BANCO_MIGRACAO};")
    servidor.psql(f"create database {BANCO_MIGRACAO};")
    return servidor.get_uri(BANCO_MIGRACAO)


def _alembic(url: str, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, "DATABASE_URL": url}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND, env=env, capture_output=True, text=True, check=check,
    )


def _conectar(url: str):
    for prefixo in ("postgres://", "postgresql://"):
        if url.startswith(prefixo):
            url = "postgresql+psycopg://" + url[len(prefixo):]
    return create_engine(url)


def _tabela_existe(conn, tabela: str) -> bool:
    return conn.execute(
        text("select exists(select 1 from information_schema.tables where table_name = :t)"),
        {"t": tabela},
    ).scalar_one()


def _definicao_check_tipo(conn) -> str:
    return conn.execute(text(
        "select pg_get_constraintdef(oid) from pg_constraint "
        "where conrelid = 'notificacoes'::regclass and conname = 'ck_notificacoes_tipo'"
    )).scalar_one()


def test_migracoes_criam_notificacoes_com_check_e_revertem(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "notificacoes")
        definicao = _definicao_check_tipo(conn)
        assert all(tipo in definicao for tipo in ("consulta_marcada", "consulta_remarcada", "consulta_cancelada"))
    _alembic(url_migracao, "downgrade", REVISAO_ANTERIOR)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "notificacoes")


def _colunas_de(conn, tabela: str) -> list[str]:
    return conn.execute(text(
        "select column_name from information_schema.columns where table_name = :t"
    ), {"t": tabela}).scalars().all()


def test_migracao_de_atendimento_cria_colunas_e_vinculo_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "recepcao_unidade")
        colunas = _colunas_de(conn, "consultas")
        for coluna in ("chegada_em", "atendimento_inicio", "atendimento_fim", "anotacao"):
            assert coluna in colunas
        definicao = conn.execute(text(
            "select pg_get_constraintdef(oid) from pg_constraint "
            "where conrelid = 'consultas'::regclass and conname = 'ck_consultas_anotacao'"
        )).scalar_one()
        assert "char_length" in definicao and "5000" in definicao
    _alembic(url_migracao, "downgrade", REVISAO_NOTIFICACOES)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "recepcao_unidade")
        colunas = _colunas_de(conn, "consultas")
        for coluna in ("chegada_em", "atendimento_inicio", "atendimento_fim", "anotacao"):
            assert coluna not in colunas


def _definicao_check(conn, tabela: str, nome: str) -> str:
    return conn.execute(text(
        "select pg_get_constraintdef(oid) from pg_constraint "
        f"where conrelid = '{tabela}'::regclass and conname = '{nome}'"
    )).scalar_one()


def _definicao_indice(conn, nome: str) -> str:
    return conn.execute(text(f"select pg_get_indexdef('{nome}'::regclass)")).scalar_one()


def test_migracao_de_avaliacoes_cria_tabela_e_tipo_de_notificacao_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "avaliacoes")
        colunas = _colunas_de(conn, "avaliacoes")
        for coluna in ("id", "consulta_id", "nota", "comentario", "criado_em"):
            assert coluna in colunas
        assert "nota >= 1" in _definicao_check(conn, "avaliacoes", "ck_avaliacoes_nota")
        assert "nota <= 5" in _definicao_check(conn, "avaliacoes", "ck_avaliacoes_nota")
        assert "char_length" in _definicao_check(conn, "avaliacoes", "ck_avaliacoes_comentario")
        assert "UNIQUE" in _definicao_check(conn, "avaliacoes", "uq_avaliacoes_consulta")
        assert "consulta_realizada" in _definicao_check_tipo(conn)
    _alembic(url_migracao, "downgrade", REVISAO_ATENDIMENTO)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "avaliacoes")
        assert "consulta_realizada" not in _definicao_check_tipo(conn)


def test_migracao_de_lista_de_espera_cria_tabelas_com_dados_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "inscricoes_espera")
        assert _tabela_existe(conn, "ofertas_vaga")
        assert "oferta_id" in _colunas_de(conn, "notificacoes")
        assert "oportunidade_vaga" in _definicao_check_tipo(conn)
        indice_inscricao = _definicao_indice(conn, "uq_inscricoes_ativas")
        assert "UNIQUE" in indice_inscricao and "'ativa'" in indice_inscricao
        indice_oferta = _definicao_indice(conn, "uq_ofertas_pendentes_inicio")
        assert "UNIQUE" in indice_oferta and "'pendente'" in indice_oferta
        # upgrade em banco com dados existentes
        conn.rollback()  # encerra a transação implícita das leituras acima
        with conn.begin():
            conn.execute(text(
                "insert into usuarios (nome, email, senha_hash, perfil, ativo, tentativas_falhas) "
                "values ('Maria', 'm@t.com', 'x', 'paciente', true, 0)"
            ))
            conn.execute(text(
                "insert into unidades (nome, nome_busca, endereco, cep, telefone, abertura, fechamento, "
                "dias_funcionamento, ativa) values ('Centro', 'centro', 'Rua A', '66000000', '91', "
                "'07:00', '19:00', '{0,1,2,3,4,5}', true)"
            ))
            conn.execute(text("insert into especialidades (nome, nome_busca) values ('Cardio', 'cardio')"))
            conn.execute(text(
                "insert into tipos_consulta (especialidade_id, nome, duracao_min, preco_centavos) "
                "values (1, 'Consulta', 30, 25000)"
            ))
            conn.execute(text(
                "insert into profissionais (nome, nome_busca, conselho, registro_numero, registro_uf, "
                "biografia, ativo) values ('Dr. A', 'dr a', 'CRM', '10000', 'PA', '', true)"
            ))
            conn.execute(text(
                "insert into consultas (paciente_id, profissional_id, unidade_id, tipo_consulta_id, inicio, "
                "fim, status, forma_pagamento, preco_centavos, remarcacoes, criado_por_id) "
                "values (1, 1, 1, 1, now() + interval '1 day', now() + interval '1 day 30 minutes', "
                "'cancelada_paciente', 'particular', 25000, 0, 1)"
            ))
            conn.execute(text(
                "insert into inscricoes_espera (paciente_id, especialidade_id, data_inicio, data_fim, "
                "status) values (1, 1, '2026-10-12', '2026-10-18', 'ativa')"
            ))
            conn.execute(text(
                "insert into ofertas_vaga (inscricao_id, consulta_origem_id, profissional_id, unidade_id, "
                "tipo_consulta_id, inicio, fim, status, expira_em) "
                "values (1, 1, 1, 1, 1, now() + interval '1 day', now() + interval '1 day 30 minutes', "
                "'pendente', now() + interval '12 hours')"
            ))
            conn.execute(text(
                "insert into notificacoes (usuario_id, tipo, titulo, texto, consulta_id, oferta_id) "
                "values (1, 'oportunidade_vaga', 'Oportunidade', 'texto', 1, 1)"
            ))
        assert conn.execute(text("select count(*) from consultas")).scalar_one() == 1
    # downgrade com notificação do tipo novo: falha esperada, transacional e sem estado parcial
    assert _alembic(url_migracao, "downgrade", REVISAO_AVALIACOES, check=False).returncode != 0
    with _conectar(url_migracao).connect() as conn:
        assert "oportunidade_vaga" in _definicao_check_tipo(conn)  # nada foi alterado
    # sem a linha do tipo novo, o downgrade restaura tudo
    with _conectar(url_migracao).begin() as conn:
        conn.execute(text("delete from notificacoes where tipo = 'oportunidade_vaga'"))
    _alembic(url_migracao, "downgrade", REVISAO_AVALIACOES)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "inscricoes_espera")
        assert not _tabela_existe(conn, "ofertas_vaga")
        assert "oferta_id" not in _colunas_de(conn, "notificacoes")
        assert "oportunidade_vaga" not in _definicao_check_tipo(conn)
        assert conn.execute(text("select count(*) from consultas")).scalar_one() == 1


def test_migracao_de_convenios_cria_tabelas_e_alteracoes_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        for tabela in ("convenios", "planos_convenio", "convenio_unidade", "profissional_convenio",
                       "carteirinhas", "pagamentos"):
            assert _tabela_existe(conn, tabela)
        assert "carteirinha_id" in _colunas_de(conn, "consultas")
        assert "convenio" in _definicao_check(conn, "consultas", "ck_consultas_forma_pagamento")
        assert "estornado" in _definicao_check(conn, "pagamentos", "ck_pagamentos_status")
        assert "cartao" in _definicao_check(conn, "pagamentos", "ck_pagamentos_forma")
        assert "valor_centavos >= 0" in _definicao_check(conn, "pagamentos", "ck_pagamentos_valor")
        assert "[0-9]{6}" in _definicao_check(conn, "convenios", "ck_convenios_ans")
        assert "UNIQUE" in _definicao_check(conn, "pagamentos", "uq_pagamentos_consulta")
        assert "UNIQUE" in _definicao_check(conn, "carteirinhas", "uq_carteirinhas_numero")
    _alembic(url_migracao, "downgrade", REVISAO_ESPERA)
    with _conectar(url_migracao).connect() as conn:
        for tabela in ("convenios", "planos_convenio", "convenio_unidade", "profissional_convenio",
                       "carteirinhas", "pagamentos"):
            assert not _tabela_existe(conn, tabela)
        assert "carteirinha_id" not in _colunas_de(conn, "consultas")


def test_migracao_de_auditoria_cria_tabela_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "registros_auditoria")
        for coluna in ("id", "usuario_id", "perfil", "acao", "entidade", "entidade_id",
                       "unidade_id", "detalhes", "criado_em"):
            assert coluna in _colunas_de(conn, "registros_auditoria")
        definicao = _definicao_check(conn, "registros_auditoria", "ck_registros_auditoria_perfil")
        for perfil in ("paciente", "profissional", "recepcao", "admin", "sistema"):
            assert perfil in definicao
        indice = _definicao_indice(conn, "ix_registros_auditoria_criado_em")
        assert "registros_auditoria" in indice
    _alembic(url_migracao, "downgrade", REVISAO_CONVENIOS)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "registros_auditoria")


def test_migracao_de_lembretes_cria_tabela_coluna_e_tipo_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "lembretes_consulta")
        assert "confirmacao_em" in _colunas_de(conn, "consultas")
        assert "24h" in _definicao_check(conn, "lembretes_consulta", "ck_lembretes_tipo")
        assert "UNIQUE" in _definicao_check(conn, "lembretes_consulta", "uq_lembretes_consulta")
        assert "lembrete_consulta" in _definicao_check_tipo(conn)
    _alembic(url_migracao, "downgrade", REVISAO_AUDITORIA)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "lembretes_consulta")
        assert "confirmacao_em" not in _colunas_de(conn, "consultas")
        assert "lembrete_consulta" not in _definicao_check_tipo(conn)


def test_migracao_de_repasses_cria_tabelas_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        for tabela in ("regras_repasses", "repasses", "ajustes_repasses"):
            assert _tabela_existe(conn, tabela)
        for coluna in ("id", "profissional_id", "unidade_id", "tipo", "percentual",
                       "valor_fixo_centavos", "vigencia_inicio", "vigencia_fim"):
            assert coluna in _colunas_de(conn, "regras_repasses")
        for coluna in ("id", "consulta_id", "regra_id", "valor_recebido_centavos", "tipo_aplicado",
                       "valor_repasse_centavos", "situacao", "liquidado_em", "liquidado_por_id",
                       "liquidado_valor_centavos", "cancelado_em"):
            assert coluna in _colunas_de(conn, "repasses")
        assert "UNIQUE" in _definicao_check(conn, "repasses", "uq_repasses_consulta")
        definicao = _definicao_check(conn, "repasses", "ck_repasses_situacao")
        for situacao in ("pendente", "liquidado", "cancelado"):
            assert situacao in definicao
        assert "percentual >= 1" in _definicao_check(conn, "regras_repasses", "ck_regras_repasses_percentual")
        assert "percentual <= 100" in _definicao_check(conn, "regras_repasses", "ck_regras_repasses_percentual")
        assert "debito_estorno" in _definicao_check(conn, "ajustes_repasses", "ck_ajustes_repasses_tipo")
    _alembic(url_migracao, "downgrade", REVISAO_LEMBRETES)
    with _conectar(url_migracao).connect() as conn:
        for tabela in ("regras_repasses", "repasses", "ajustes_repasses"):
            assert not _tabela_existe(conn, tabela)


def test_migracao_de_salas_cria_tabela_coluna_e_indice_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "salas")
        colunas = _colunas_de(conn, "salas")
        for coluna in ("id", "unidade_id", "nome", "codigo", "tipo", "ativa", "criado_em"):
            assert coluna in colunas
        assert "consultorio" in _definicao_check(conn, "salas", "ck_salas_tipo")
        assert "UNIQUE" in _definicao_check(conn, "salas", "uq_salas_unidade_codigo")
        assert "sala_id" in _colunas_de(conn, "consultas")
        indice = _definicao_indice(conn, "uq_consultas_sala_inicio_ativa")
        assert "UNIQUE" in indice and "sala_id" in indice
    _alembic(url_migracao, "downgrade", REVISAO_REPASSES)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "salas")
        assert "sala_id" not in _colunas_de(conn, "consultas")


def test_migracao_de_painel_de_chamadas_cria_tabelas_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "senhas_atendimento")
        assert _tabela_existe(conn, "chamadas_painel")
        colunas = _colunas_de(conn, "senhas_atendimento")
        for coluna in ("id", "consulta_id", "unidade_id", "dia", "senha", "criado_em"):
            assert coluna in colunas
        assert "UNIQUE" in _definicao_check(conn, "senhas_atendimento", "uq_senhas_atendimento_unidade_dia")
        colunas = _colunas_de(conn, "chamadas_painel")
        for coluna in ("id", "consulta_id", "unidade_id", "sala_id", "senha",
                       "chamado_por_id", "chamado_em"):
            assert coluna in colunas
        assert "chamadas_painel" in _definicao_indice(conn, "ix_chamadas_painel_unidade_em")
    _alembic(url_migracao, "downgrade", REVISAO_SALAS)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "senhas_atendimento")
        assert not _tabela_existe(conn, "chamadas_painel")


def test_check_de_anotacao_recusa_acima_de_5000_no_banco(db):
    """O CHECK do modelo (mesma definição da migração) recusa anotação > 5.000."""
    centro = criar_unidade(db)
    esp = criar_especialidade(db, tipos=(("Consulta", 30, 25000),))
    prof = criar_profissional(db, especialidades=[esp], unidades=[centro])
    paciente = criar_usuario(db)
    consulta = criar_consulta(db, paciente, prof, centro, esp.tipos[0], local("2026-10-12 09:00"))
    consulta.anotacao = "x" * 5001
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    consulta.anotacao = "x" * 5000  # no limite, passa
    db.commit()


def test_migracao_de_anamnese_cria_tabela_com_constraints_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "anamneses")
        colunas = _colunas_de(conn, "anamneses")
        for coluna in ("id", "consulta_id", "versao", "status", "respostas",
                       "respondido_por_id", "criado_em", "atualizado_em",
                       "submetida_em", "revisada_em", "revisada_por_id"):
            assert coluna in colunas
        for status in ("rascunho", "submetida"):
            assert status in _definicao_check(conn, "anamneses", "ck_anamneses_status")
        assert "versao >= 1" in _definicao_check(conn, "anamneses", "ck_anamneses_versao")
        assert "jsonb_typeof" in _definicao_check(conn, "anamneses", "ck_anamneses_respostas_obj")
        assert "UNIQUE" in _definicao_check(conn, "anamneses", "uq_anamneses_consulta_versao")
        indice = _definicao_indice(conn, "uq_anamneses_consulta_rascunho")
        assert "UNIQUE" in indice and "'rascunho'" in indice
    _alembic(url_migracao, "downgrade", REVISAO_PAINEL)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "anamneses")


def test_migracao_de_documentos_cria_tabela_com_checks_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "documentos")
        colunas = _colunas_de(conn, "documentos")
        for coluna in ("id", "paciente_id", "consulta_id", "titulo", "categoria", "nome_arquivo",
                       "mime", "tamanho", "conteudo", "enviado_por_id", "criado_em"):
            assert coluna in colunas
        definicao_categoria = _definicao_check(conn, "documentos", "ck_documentos_categoria")
        for categoria in ("exames", "laudos", "encaminhamentos", "receitas_externas", "outros"):
            assert categoria in definicao_categoria
        definicao_mime = _definicao_check(conn, "documentos", "ck_documentos_mime")
        for mime in ("application/pdf", "image/jpeg", "image/png"):
            assert mime in definicao_mime
        assert "10485760" in _definicao_check(conn, "documentos", "ck_documentos_tamanho")
        assert "char_length" in _definicao_check(conn, "documentos", "ck_documentos_titulo")
    _alembic(url_migracao, "downgrade", REVISAO_ANAMNESE)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "documentos")


def test_migracao_de_termos_consentimento_cria_tabelas_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        for tabela in ("termos_consentimento", "versoes_termos_consentimento", "solicitacoes_aceite"):
            assert _tabela_existe(conn, tabela)
        # colunas e FK cíclica
        colunas_termos = _colunas_de(conn, "termos_consentimento")
        assert "versao_atual_id" in colunas_termos
        # índice parcial de pendente duplicado
        indice = _definicao_indice(conn, "uq_solicitacao_pendente_por_paciente_versao")
        assert "UNIQUE" in indice and "pendente" in indice
        # check de status
        definicao_status = _definicao_check(conn, "solicitacoes_aceite", "ck_solicitacoes_status")
        for status in ("pendente", "aceito", "recusado", "expirado"):
            assert status in definicao_status
    _alembic(url_migracao, "downgrade", REVISAO_TERMOS_CONSENTIMENTO_ANTERIOR)
    with _conectar(url_migracao).connect() as conn:
        for tabela in ("termos_consentimento", "versoes_termos_consentimento", "solicitacoes_aceite"):
            assert not _tabela_existe(conn, tabela)


def test_migracao_de_recorrencia_cria_tabela_e_coluna_e_reverte(url_migracao):
    _alembic(url_migracao, "upgrade", "head")
    with _conectar(url_migracao).connect() as conn:
        assert _tabela_existe(conn, "series_recorrentes")
        colunas = _colunas_de(conn, "series_recorrentes")
        for coluna in (
            "id", "paciente_id", "profissional_id", "unidade_id", "tipo_consulta_id",
            "sala_id", "data_inicial", "data_final", "quantidade_sessoes",
            "periodicidade", "dias_semana", "horario", "duracao_min",
            "observacao", "ativa", "criado_por_id", "criado_em", "atualizado_em",
        ):
            assert coluna in colunas
        assert "serie_id" in _colunas_de(conn, "consultas")
        definicao = _definicao_check(conn, "series_recorrentes", "ck_series_periodicidade")
        for tipo in ("diaria", "semanal", "quinzenal", "mensal"):
            assert tipo in definicao
        indice = _definicao_indice(conn, "ix_consultas_serie_id")
        assert "consultas" in indice and "serie_id" in indice
    _alembic(url_migracao, "downgrade", REVISAO_TERMOS_CONSENTIMENTO)
    with _conectar(url_migracao).connect() as conn:
        assert not _tabela_existe(conn, "series_recorrentes")
        assert "serie_id" not in _colunas_de(conn, "consultas")
