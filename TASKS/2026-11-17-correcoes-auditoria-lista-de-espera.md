# Tarefas — Correções da auditoria técnica da Lista de Espera (M1 e M2)

- [x] Spec: seção "Correções da auditoria técnica (2026-11-17)" em SPEC/2026-11-15-lista-de-espera.md
- [x] M1: `obter_para_transicao` com `populate_existing` em `agendamento/service.py`; `atendimento/service.py` importa a função
- [x] M1: `cancelar()` com lock da consulta primeiro, revalidação no estado novo e flush antes do lock do profissional
- [x] M1: `remarcar()` idem, com validação de remarcações no estado novo
- [x] M2: `_expirar_vencidas_do_intervalo` em `espera/service.py`, chamado em `liberar_vaga` e `_avancar`
- [x] M2: `_criar_oferta_isolada` (savepoint) + `_nome_constraint`; `_commit` distingue constraints
- [x] Testes A–E + savepoint em `tests/backend/test_espera.py`
- [x] Suíte backend completa verde (`.venv/Scripts/python.exe -m pytest` → 302 passed)
- [x] Suíte frontend e build verdes (`npm test` → 81 passed; `npm run build` OK)
