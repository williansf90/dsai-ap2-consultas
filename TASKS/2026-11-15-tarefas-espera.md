# Tarefas — Lista de Espera Inteligente (V1)

Spec: `SPEC/2026-11-15-lista-de-espera.md` · Plano: `PLAN/2026-11-15-plano-lista-de-espera.md`

- [x] T1 — Migration `a9c8b7d6e5f4` (tabelas, índices, notificações) + modelos `app/espera/`
- [x] T2 — Notificações: tipo `oportunidade_vaga`, `oferta_id`, textos, `notificar_oferta_vaga`
- [x] T3 — `app/espera/`: schemas, service (inscrições, matching FIFO, ofertas, reaper, invalidação) e router + `main.py`
- [x] T4 — Hooks no agendamento: invalidação no `_criar`, `liberar_vaga` em cancelar/remarcar, reaper antes das escritas
- [x] T5 — Testes backend (`test_espera.py`, 33 cenários) + teste de migration + suíte completa
- [x] T6 — Frontend paciente: `InscricaoForm`, `MinhasInscricoes`, `Oportunidades` (contagem regressiva, aceite/recusa)
- [x] T7 — Frontend recepção/admin: `PainelEspera` + rotas e menus
- [x] T8 — Navegação da notificação `/espera/ofertas?oferta={id}` com destaque
- [x] T9 — Testes frontend (`espera.test.tsx`, 13 testes) + suíte completa
- [x] T10 — Builds e relatório final (sem commit/push/deploy)

Resultados: backend **296 testes passando** · frontend **81 testes passando** (12 arquivos) ·
build do frontend OK (tsc + vite) · head do Alembic: `a9c8b7d6e5f4`.
