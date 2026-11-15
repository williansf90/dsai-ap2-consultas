# Plano — Avaliações e Reputação dos Profissionais (V1)

Spec: `SPEC/2026-11-15-avaliacoes-e-reputacao.md`

## Análise prévia (concluída)

- Status "concluída" = `realizada` em `app/agendamento/models.py`; transição final acontece
  em `app/atendimento/service.py:finalizar`.
- Não existe tabela/modelo de avaliações. `nota_media`/`total_avaliacoes` são defaults
  vazios nos schemas de `app/busca/schemas.py` — serão preenchidos com agregação real.
- Notificações internas existem com CHECK `ck_notificacoes_tipo`; novo tipo exige alteração
  da constraint na mesma migration.
- Head do Alembic: `d4a8c1e6b3f2`.
- Auth via `exige_perfil`/`usuario_atual`; erros padronizados (`ErroDominio`);
  paginação em `app/core/paginacao.py` (`paginar`).

## Estratégia

1. **Backend em módulo novo** `app/avaliacoes/` (models, schemas, service, router),
   registrado em `app/modelos.py` e `app/main.py`, seguindo o padrão dos módulos atuais.
   - Modelo `Avaliacao` com unicidade no banco (`consulta_id` UNIQUE), CHECKs de nota e
     comentário, FK com CASCADE.
   - Agregação da reputação em SQL (`avg` + `round(..., 1)` + `count`), em lote para a
     busca (sem N+1).
2. **Integração pontual**: `com_permissoes` ganha o flag `avaliada` (calculado em lote em
   `minhas`); `buscar` e `profissional_publico` preenchem a reputação real.
3. **Notificação** `consulta_realizada` criada dentro da transação de `finalizar`;
   textos em `app/notificacoes/textos.py`.
4. **Frontend** em `src/frontend/src/features/avaliacoes/` (Estrelas, formulário,
   MinhasAvaliações) + alterações em MinhasConsultas, PaginaProfissional, Layout, App e
   CentralNotificacoes.
5. **Testes**: backend `tests/backend/test_avaliacoes.py` (15 critérios + duplicidade no
   banco + notificação + busca), teste de migration em `test_migracoes.py`; frontend
   `tests/frontend/avaliacoes.test.tsx` (8 critérios). Rodar suítes completas e build.

## Tarefas

Ver `TASKS/2026-11-15-tarefas-avaliacoes.md`.

## Entrega

Sem commit/push/deploy (revisão manual antes do Render). Ao final: lista de arquivos,
como aplicar a migration, endpoints, fluxos, contagem de testes e comandos.
