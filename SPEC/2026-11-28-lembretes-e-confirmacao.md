# Lembretes Automáticos e Confirmação de Consultas — MVP (2026-11-28)

Lembretes por notificação interna (24 h e 2 h antes) disparados por rotina agendável, e
confirmação de presença pelo próprio paciente, integrada a Minhas consultas.
Complementa `SPEC/2026-09-30-agendamento.md`, `SPEC/2026-09-30-check-in-e-atendimento.md` e
`SPEC/2026-09-30-notificacoes.md`, sem alterá-las.

## 1. Objetivo

Reduzir faltas: lembrar o paciente da consulta em dois momentos e registrar a confirmação
de presença dele. A confirmação **não substitui o check-in** — o check-in continua sendo o
fluxo da unidade no dia (status `confirmada`); a confirmação é um RSVP do paciente,
registrado sem mudar o status (nenhum status novo é criado).

## 2. Lembretes automáticos

### Regras

- **RL1 — Momentos.** Primeiro lembrete "24 h antes" (enviado quando faltam entre 23 h e
  25 h para o início); segundo lembrete "2 h antes" (entre 1 h 45 min e 2 h 15 min).
  Janelas de tolerância para a cadência do agendador, comparadas no horário absoluto
  (`inicio - agora`, UTC) — o fuso local só afeta a exibição do horário na mensagem.
- **RL2 — Destino e conteúdo.** Notificação interna (`notificacoes`, tipo novo
  `lembrete_consulta`) para o paciente da consulta, com profissional, tipo, unidade e
  data/hora local. **Nenhuma informação clínica.**
- **RL3 — Quem recebe.** Consultas com status `marcada` ou `confirmada`; nunca
  `cancelada_paciente`, `cancelada_clinica`, `realizada` ou `faltou`.
- **RL4 — Sem duplicidade.** Tabela `lembretes_consulta` com `UNIQUE (consulta_id, tipo)`;
  a rotina usa `INSERT ... ON CONFLICT DO NOTHING` e só cria a notificação quando a linha
  foi inserida de fato — execuções concorrentes da rotina resultam em **uma** notificação.
- **RL5 — Execução.** Rotina por comando (`python -m app.lembretes`, padrão do
  `app.seed`), sem depender de requisições; apropriada para Render Cron (documentado
  `cronJobs` no `render.yaml`, cadência sugerida de 15 min). Sem endpoint HTTP para
  disparar.
- **RL6 — Transação.** Cada par lembrete+notificação é gravado na mesma transação; a
  rotina processa em lote e commita ao final.

### Remarcação e cancelamento

- O lembrete é sempre calculado a partir de `consulta.inicio` **no momento da execução** —
  nunca agenda envios futuros. Remarcação cria outra consulta (`cancelada_*` a antiga):
  a antiga não gera lembretes e a nova gera os seus próprios.
- Cancelamento tira a consulta dos status aptos; lembretes e notificações já enviados são
  **preservados** (tabelas append-only; `notificacoes.consulta_id` é `SET NULL`, não apaga).

## 3. Confirmação de presença

- **RC1 — Endpoint.** `POST /api/consultas/{consulta_id}/confirmar` (perfil paciente).
- **RC2 — Identidade pela sessão.** O paciente é o do token; consulta de outro paciente
  (ou inexistente) → 404, sem revelar a existência.
- **RC3 — Estados.** Só consulta com status `marcada` pode ser confirmada; canceladas,
  realizadas, com falta, em atendimento ou já com check-in → 422 com motivo.
- **RC4 — Idempotência.** Confirmar de novo é sucesso (200) sem efeito colateral: a
  confirmação é a coluna `consultas.confirmacao_em` (timestamp, nula até a primeira
  confirmação) e o status não muda.
- **RC5 — Remarcação.** A nova consulta nasce sem confirmação (`confirmacao_em` nula) —
  confirmar a consulta antiga não vale para a nova.
- **RC6 — Exposição.** A resposta usa o `ConsultaOut` existente acrescido de
  `confirmacao_em`; nada além dos dados que o paciente já vê em Minhas consultas.

## 4. Modelo e migração

- Tabela `lembretes_consulta`: `id`, `consulta_id` (FK CASCADE), `tipo` CHECK
  `IN ('24h','2h')`, `criado_em`, `UNIQUE (consulta_id, tipo)`.
- Coluna `consultas.confirmacao_em` (timestamp com fuso, nullable).
- Tipo de notificação `lembrete_consulta` no CHECK `ck_notificacoes_tipo` (drop/recreate,
  padrão da migração de avaliações). Downgrade completo.

## 5. Frontend (Minhas consultas)

No cartão da consulta: quando `confirmacao_em` preenchida, exibe "Presença confirmada"
com a data/hora; quando `status = 'marcada'` e sem confirmação, botão **Confirmar
presença** que chama o endpoint e atualiza o cartão; erros da API aparecem no padrão
existente. Cancelamento, remarcação, avaliação, comprovante PDF e exportação iCal são
preservados. Responsivo e acessível (botões e textos no padrão atual).

## 6. Critérios de aceitação

1. Consulta `marcada` 24 h à frente gera lembrete `24h`; 2 h à frente, `2h`; fora das
   janelas, nada.
2. Duas execuções da rotina (inclusive concorrentes) geram uma única notificação.
3. Canceladas, realizadas e com falta não geram lembretes.
4. Remarcação: nenhum lembrete da data antiga; a nova consulta recebe os seus.
5. O paciente da consulta confirma (200, `confirmacao_em` gravado); outro paciente recebe
   404; estados não confirmáveis recebem 422; confirmar duas vezes é idempotente;
   recepção/profissional → 403 e sem autenticação → 401.
6. A notificação de lembrete não contém informação clínica.
7. Minhas consultas mostra a situação da confirmação, o botão quando aplicável, o
   feedback de sucesso e o erro da API.
8. Suítes completas e build passam; migração aplica e reverte.

Critérios 1–6: testes de backend. Critério 7: testes de frontend.
