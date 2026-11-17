# Plano — Correções da auditoria técnica da Lista de Espera (M1 e M2)

Data: 2026-11-17
Base: auditoria técnica da V1 + SPEC/2026-11-15-lista-de-espera.md (seção "Correções da
auditoria técnica", editada nesta mesma mudança).

Escopo: implementar exclusivamente as correções M1 e M2. Não fazer commit/push/deploy
(instrução da auditoria — a spec/plano/tarefas também ficam sem commit). Preservar as
alterações locais existentes; não tocar em avaliações, migrations antigas ou seed.

## 1. M1 — Unificar a ordem de locks

- Levar `obter_para_transicao` (SELECT ... FOR UPDATE OF consultas) para
  `agendamento/service.py`, acrescentando `populate_existing` (leitura atualizada após o
  lock, derrotando o identity map); `atendimento/service.py` passa a importar a função.
- `cancelar()` e `remarcar()`: `processar()` → lock da consulta → revalidação no estado
  novo → flush do UPDATE da consulta → `liberar_vaga()` (lock do profissional + ofertas)
  → commit único. Ordem global: consulta → profissional → ofertas.
- Análise de caminhos que bloqueiam consulta e profissional: atendimento só bloqueia a
  consulta; reaper/aceite/recusa só bloqueiam profissional + ofertas (as FKs dos INSERTs
  tomam KEY SHARE na consulta de origem, mas o avanço só insere quando o horário está
  livre — consulta de origem inativa —, sem formar ciclo com o lock FOR UPDATE).

## 2. M2 — Processamento direcionado + savepoint

- `espera/service.py`: `_expirar_vencidas_do_intervalo` (expira, sob o lock do
  profissional, as pendentes vencidas conflitantes com o intervalo) chamado em
  `liberar_vaga` e `_avancar` antes da verificação de pendência.
- `_criar_oferta_isolada`: criação em savepoint; `uq_ofertas_pendentes_inicio` →
  sentinela "vaga já ofertada" (para a busca); `uq_ofertas_inscricao_vaga` → pula o
  candidato; sem duplicata e sem notificação duplicada; outras violações propagam.
- `_commit`: identifica a constraint violada (`exc.orig.diag` + fallback por regex);
  só `uq_consultas_profissional_inicio_ativa` vira 409; o resto propaga.

## 3. Testes (PostgreSQL real — conftest já usa pgserver/TEST_DATABASE_URL)

Em `tests/backend/test_espera.py`:
- Teste A: cancelar × remarcar concorrentes (Barrier + 2 threads, sessões próprias).
- Teste B: remarcar × remarcar concorrentes.
- Teste C: mais de 50 ofertas vencidas; a conflitante (id 61) fora do lote do reaper.
- Teste D: cancelamento concorrente duplicado.
- Teste E: remarcação com oferta equivalente já existente (sem duplicata).
- Teste de savepoint isolado (a transação maior preserva as escritas).

## 4. Regressão

- Backend completo: `.venv/Scripts/python.exe -m pytest`
- Frontend: `cd src/frontend && npm test && npm run build`

## Não fazer

- Commit/push/deploy; `git reset`/`clean`/`stash`.
- Alterar avaliações, migrations antigas, seed ou funcionalidades fora do escopo.
- Reduzir/remover testes anteriores.
