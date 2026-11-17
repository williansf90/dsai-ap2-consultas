# Plano — Lista de Espera Inteligente (V1)

Spec: `SPEC/2026-11-15-lista-de-espera.md`

## Estratégia

1. **Módulo novo** `app/espera/` (models, schemas, service, router) + migration `a9c8b7d6e5f4`
   (down_revision `f1e2d3c4b5a6`, head confirmado) criando `inscricoes_espera` e
   `ofertas_vaga`, ampliando `notificacoes` (`oferta_id` + tipo `oportunidade_vaga`).
2. **Concorrência**: sem reserva da vaga. Protocolo de locks com ordem fixa
   (linha do profissional → linha da oferta) em todas as operações de vaga (criação de
   oferta, aceite, recusa, reaper, agendamento público). Verificação transacional de
   sobreposição de pendentes + índice único parcial como rede extra. Aceite reusa
   `_criar`/`_commit`/`_horario_livre` do agendamento (sem duplicar lógica).
3. **Hooks pontuais no agendamento**: `_criar` invalida ofertas pendentes sobrepostas na
   mesma transação (com `oferta_id` de exceção); `cancelar`/`remarcar` chamam o reaper
   (antes de qualquer escrita) e `liberar_vaga` (na transação do cancelamento).
4. **Expiração lazy**: `processar()` com commit próprio, idempotente, disparado nas
   leituras/interações relevantes; sem threads nem cron.
5. **Frontend** em `features/espera/` reusando `/publico/filtros`, `/fila/unidades`,
   `/clinicas/profissionais` e os padrões de react-query/mockFetch.

## Tarefas

Ver `TASKS/2026-11-15-tarefas-espera.md`.

## Entrega

Sem commit/push/deploy (revisão manual antes do Render). Ao final: arquivos, migration,
endpoints, regras, estratégias, fluxos, testes, build, pendências.
