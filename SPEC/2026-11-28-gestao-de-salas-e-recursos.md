# Gestão de Salas e Recursos — MVP (2026-11-28)

Cadastro administrativo de salas por unidade e alocação automática de sala na criação de
consultas, com garantia de não sobreposição, permissões por perfil/unidade e auditoria.
Complementa `SPEC/2026-09-30-agendamento.md` (a consulta passa a ter uma sala) e
`SPEC/2026-11-28-trilha-de-auditoria.md` (novos eventos auditados).

## 1. Objetivo

Permitir que cada unidade cadastre suas salas físicas e que o sistema reserve uma sala para
cada consulta automaticamente, sem sobreposição de horários, com liberação em cancelamento/
remarcação e histórico preservado.

## 2. Escopo

### Dentro do escopo

- Cadastro, edição, desativação e reativação de salas (admin).
- Alocação automática de sala na criação de consulta, dentro da transação existente.
- Ocupação diária por unidade, com filtros (recepção nas unidades vinculadas; admin em todas).
- Exibição da sala na agenda do profissional, na fila da recepção e no detalhe da consulta.
- Auditoria de cadastro/edição/desativação/reativação de sala e de alocação/liberação.

### Fora do escopo (sem alterar specs históricas)

- Recursos não-sala (equipamentos, kits), manutenção programada e bloqueios de sala.
- Compatibilidade automática entre tipo de consulta e tipo de sala: a alocação considera
  apenas disponibilidade no intervalo. O tipo da sala é classificatório (filtros e relatórios).
- Troca manual de sala, mapa visual da unidade, exclusão física de sala.

## 3. Modelo de dados

Nova tabela `salas` (migração Alembic com downgrade):

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | |
| `unidade_id` | FK `unidades.id` ON DELETE RESTRICT | sala pertence a exatamente uma unidade |
| `nome` | string(120) | ex.: "Consultório 1" |
| `codigo` | string(20) | ex.: "C1"; único dentro da unidade (`uq_salas_unidade_codigo`) |
| `tipo` | string(20) | CHECK `IN ('consultorio','procedimento','outro')` |
| `ativa` | boolean | default true |
| `criado_em` | timestamp com fuso | `now()` do banco |

Nova coluna em `consultas`:

| Coluna | Tipo | Observações |
|---|---|---|
| `sala_id` | FK `salas.id` ON DELETE SET NULL, nullable | nula quando a unidade não tem salas cadastradas; preservada em consultas realizadas/canceladas (histórico) |

Índice de segurança no banco (mesma técnica de `uq_consultas_profissional_inicio_ativa`):
`uq_consultas_sala_inicio_ativa` — UNIQUE parcial em `(sala_id, inicio)` WHERE
`sala_id IS NOT NULL AND status IN ('marcada','confirmada','em_atendimento')`.

## 4. Regras de negócio

### Cadastro (RN1)

- **RN1.1** — O código da sala é único dentro da unidade (violação → 409 "Já existe uma sala
  com este código nesta unidade.").
- **RN1.2** — A sala é criada ativa; `unidade_id` é definido na criação e não pode ser
  alterado na edição (preserva a integridade do histórico de alocações).
- **RN1.3** — Desativar uma sala com consultas futuras ativas alocadas a ela devolve 409 com
  a lista das consultas (mesmo padrão da desativação de unidade em
  `SPEC/2026-09-30-clinicas-e-profissionais.md`); desativação não apaga alocações históricas.
- **RN1.4** — Não existe exclusão física de sala (apenas desativação); `ON DELETE SET NULL`
  em `consultas.sala_id` é apenas defesa do banco.

### Alocação automática (RN2)

- **RN2.1** — Na criação de consulta, o sistema seleciona uma sala ativa da unidade da
  consulta, livre no intervalo `[inicio, fim)` real da consulta (duração do tipo de consulta),
  e a reserva **na mesma transação** da criação.
- **RN2.2** — Unidade sem salas cadastradas: fluxo atual é preservado — a consulta é criada
  sem sala (`sala_id` nulo), sem erro.
- **RN2.3** — Unidade com salas, mas nenhuma disponível no intervalo: 409
  "Nenhuma sala disponível nesta unidade para o horário escolhido." e a consulta não é criada.
- **RN2.4** — Ocupam a sala as consultas com status `marcada`, `confirmada` e
  `em_atendimento` (`STATUS_ATIVOS`). Sobreposição = `a.inicio < b.fim AND b.inicio < a.fim`.
- **RN2.5** — A escolha da sala não é recebida do cliente: o backend sempre decide.

### Concorrência (RN3)

- **RN3.1** — Duas criações simultâneas nunca reservam a mesma sala no mesmo intervalo.
- **RN3.2** — A seleção e a reserva rodam sob o lock `FOR UPDATE` da linha da **unidade**,
  adquirido **depois** do lock do profissional (ordem única de locks do projeto:
  linha da consulta → profissional → unidade). Quem perde a corrida relê o estado novo após
  o lock e recebe o conflito controlado (409), nunca deadlock.
- **RN3.3** — O índice único parcial `uq_consultas_sala_inicio_ativa` é a rede de segurança
  no banco: `IntegrityError` nele vira 409 (mesmo tratamento de
  `uq_consultas_profissional_inicio_ativa` em `agendamento/service.py`).
- **RN3.4** — A garantia de não sobreposição não depende de validação no frontend.

### Cancelamento e remarcação (RN4)

- **RN4.1** — Cancelamento libera a sala: o status deixa de ser ativo e a sala volta a estar
  disponível para novos agendamentos no intervalo. A liberação é implícita na transição de
  status; `sala_id` permanece na consulta (histórico).
- **RN4.2** — Remarcação: a consulta antiga é cancelada (libera a sala antiga) e a nova
  consulta recebe uma sala compatível com a nova data/unidade — tudo em uma única transação.
- **RN4.3** — Falha na remarcação (ex.: nenhuma sala disponível no novo horário) sofre
  rollback completo: a consulta original continua com status e sala originais.
- **RN4.4** — Registrar falta (`faltou`) também libera a sala (status deixa de ser ativo).

### Permissões (RN5)

| Ação | admin | recepção | profissional | paciente |
|---|---|---|---|---|
| Cadastrar/editar/desativar/reativar sala | ✅ | — | — | — |
| Listar salas e ocupação | ✅ (todas as unidades) | ✅ (só unidades vinculadas) | — | — |
| Ver a sala das próprias consultas | ✅ | ✅ | ✅ (próprias) | ✅ (próprias) |

- **RN5.1** — Recepção só consulta salas/ocupação de unidades vinculadas a ela
  (`recepcao_unidade`); filtrar por unidade não vinculada devolve 403 (mesmo padrão da
  auditoria) — o backend nunca confia em `unidade_id` vindo do frontend para autorizar.
- **RN5.2** — Profissional vê a sala das consultas da própria agenda (id derivado do token).
- **RN5.3** — Paciente não acessa nenhum endpoint administrativo de salas (403).

### Auditoria (RN6)

Eventos novos na trilha (`SPEC/2026-11-28-trilha-de-auditoria.md`), gravados na **mesma
transação** da operação (rollback da operação = rollback do registro):

| Operação | Ação | Entidade | Unidade | Responsável |
|---|---|---|---|---|
| Criar sala | `sala.criar` | `sala` | da sala | admin |
| Editar sala | `sala.editar` | `sala` | da sala | admin |
| Desativar sala | `sala.desativar` | `sala` | da sala | admin |
| Reativar sala | `sala.reativar` | `sala` | da sala | admin |
| Alocação automática | `sala.alocar` | `sala` | da consulta | sistema/usuário da marcação |
| Liberação (cancelar/remarcar/faltou) | `sala.liberar` | `sala` | da consulta | usuário da operação |

`detalhes` de `sala.alocar`/`sala.liberar` incluem `consulta_id`, `inicio`, `fim` e
`motivo` (na liberação: `cancelamento`, `remarcacao` ou `falta`).

## 5. API

| Método | Rota | Perfil | Descrição |
|---|---|---|---|
| GET | `/api/salas` | admin, recepção | lista paginada; filtros `unidade_id`, `tipo`, `q`, `ordem` |
| POST | `/api/salas` | admin | cadastra sala (201) |
| PATCH | `/api/salas/{id}` | admin | edita nome/código/tipo (nunca `unidade_id`) |
| POST | `/api/salas/{id}/desativar` | admin | desativa (409 com consultas futuras) |
| POST | `/api/salas/{id}/reativar` | admin | reativa |
| GET | `/api/salas/ocupacao?unidade_id=&data=&tipo=` | admin, recepção | ocupação do dia: consultas ativas com sala, horários, paciente e profissional |

`ConsultaOut` (e `FilaItem`) ganha o campo opcional `sala: {id, nome, codigo, tipo} | null`.

## 6. Frontend

- **`/admin/salas`** (admin): listagem com filtros (unidade, tipo, texto), cadastro, edição,
  desativação/reativação e ocupação diária (filtros: unidade, data, tipo de sala).
- **`/recepcao/salas`** (recepção): ocupação diária e listagem somente das unidades vinculadas
  (sem controles de gestão).
- Sala exibida em: agenda do profissional, fila do dia da recepção e detalhe/minhas consultas
  ("Sala: Consultório 1 (C1)"). Ocultada quando a consulta não tem sala.
- Mantém identidade visual, responsividade, acessibilidade e estados de carregamento,
  erro e vazio. Sem dependências novas.

## 7. Critérios de aceitação

Cada critério vira pelo menos um teste (backend pytest em PostgreSQL temporário; frontend
Vitest + Testing Library).

1. Admin cadastra, edita, desativa e reativa sala; código duplicado na mesma unidade → 409;
   código repetido em outra unidade é permitido.
2. Consulta criada em unidade com salas recebe uma sala ativa e livre; unidade sem salas
   cria a consulta sem sala (sem erro).
3. Todas as salas ocupadas no intervalo → 409 com mensagem compreensível; sobreposição é
   detectada para durações diferentes (ex.: 30 min × 60 min com inícios distintos).
4. Dois agendamentos simultâneos no mesmo horário não reservam a mesma sala (um recebe a
   sala; o outro recebe outra sala ou 409); teste com threads e barreira.
5. Cancelamento libera a sala (novo agendamento a ocupa) e a consulta cancelada preserva
   `sala_id` no histórico.
6. Remarcação libera a sala antiga e reserva uma nova; falha na nova reserva deixa a
   consulta original intacta (status e sala).
7. Salas de uma unidade nunca são alocadas em outra; recepção sem vínculo recebe 403.
8. Permissões: paciente/profissional não acessam endpoints administrativos (403);
   profissional e paciente veem a sala das próprias consultas.
9. Auditoria registra `sala.criar`, `sala.editar`, `sala.desativar`, `sala.reativar`,
   `sala.alocar` e `sala.liberar` na mesma transação.
10. Migração aplica do zero e reverte; suíte completa backend + frontend e build de produção
    passam.
