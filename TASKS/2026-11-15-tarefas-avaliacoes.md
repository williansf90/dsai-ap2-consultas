# Tarefas — Avaliações e Reputação (V1)

Spec: `SPEC/2026-11-15-avaliacoes-e-reputacao.md` · Plano: `PLAN/2026-11-15-plano-avaliacoes.md`

- [x] T1 — Migration `avaliacoes` + CHECK de notificação (`consulta_realizada`)
- [x] T2 — Modelo `Avaliacao` + registro em `app/modelos.py`
- [x] T3 — Módulo `app/avaliacoes/` (schemas, service, router) + `app/main.py`
- [x] T4 — Reputação real na busca e no perfil público (`app/busca`)
- [x] T5 — Flag `avaliada` em `minhas` (`com_permissoes`)
- [x] T6 — Notificação `consulta_realizada` no `finalizar` + textos
- [x] T7 — Testes backend (`test_avaliacoes.py`) + teste de migration + suíte completa
- [x] T8 — Frontend: Estrelas, formulário, Minhas Consultas
- [x] T9 — Frontend: Minhas Avaliações (profissional) + rota/menu
- [x] T10 — Frontend: perfil público com estrelas e comentários paginados
- [x] T11 — Frontend: notificação direciona para a consulta
- [x] T12 — Testes frontend (`avaliacoes.test.tsx`) + suíte completa
- [x] T13 — Builds e relatório final (sem commit/push/deploy)

Resultados: backend 262 testes passando · frontend 67 testes passando (11 arquivos) ·
build do frontend OK (tsc + vite) · head do Alembic: `f1e2d3c4b5a6`.
