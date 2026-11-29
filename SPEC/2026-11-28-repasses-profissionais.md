# Repasses e Comissões dos Profissionais — MVP (2026-11-28)

Gestão do valor devido a cada profissional (repasse/comissão) sobre consultas **particulares
efetivamente pagas**. Complementa `SPEC/2026-11-28-convenios-e-pagamento-mvp.md` (de onde vêm os
pagamentos), `SPEC/2026-11-28-relatorios-financeiros.md` (de onde vem a convenção de centavos,
fuso e filtros) e `SPEC/2026-11-28-trilha-de-auditoria.md` (de onde vem o módulo de auditoria
reutilizado aqui). Não altera specs históricas.

## 1. Objetivo

Responder "quanto a clínica deve a cada profissional" e permitir que o admin configure as regras,
acompanhe pendências e registre liquidações, e que o profissional consulte seu próprio extrato —
com precisão financeira (centavos, sem float), integridade histórica (snapshots, nada é apagado),
segurança (isolamento por profissional e unidade) e integração com pagamentos e auditoria existentes.

## 2. Escopo

### No escopo

1. Regras de repasse por **profissional e unidade**, percentual do valor recebido ou valor fixo
   por consulta, com vigência inicial e final.
2. Geração automática do repasse quando a consulta estiver **realizada** e o pagamento particular
   estiver **pago** — em qualquer ordem entre pagamento e finalização, sem duplicidade.
3. Estornos: antes da liquidação cancelam o repasse pendente; depois da liquidação preservam o
   histórico e geram débito (ajuste) correspondente.
4. Liquidação manual pelo admin (registro de data, valor e responsável; sem transferência bancária).
5. Consultas: lista com filtros (período, profissional, unidade, situação), resumo mensal por
   profissional, detalhamento do cálculo, extrato do profissional.
6. Auditoria de criação/alteração de regras e de geração, cancelamento, ajuste e liquidação de
   repasses, no módulo existente e na mesma transação.
7. Frontend: configuração de regras, gestão de repasses/liquidações/fechamento mensal (admin) e
   extrato (profissional), com CSV, carregamento, erro e vazio.

### Fora do escopo

- **Convênios**: só existem pagamentos para consultas `particular`; repasses de convênio ficam para
  quando houver faturamento/recebimento de convênios.
- Contabilidade completa, conciliação bancária, transferência bancária/Pix real, emissão de recibos.
- Estorno manual de pagamentos (segue fora do MVP de convênios), baixa parcial, parcelamento.
- Edição/exclusão de repasses gerados (imutáveis; só transições de situação previstas abaixo).
- Regras por tipo de consulta, por forma de pagamento ou por faixa de valor.
- Backfill: consultas realizadas/pagas antes desta funcionalidade não geram repasse retroativamente.
- Exclusão de regras (regras são preservadas; vigência termina via `vigencia_fim`).

## 3. Modelo de dados

Migração Alembic única após `b5c3a1d9e7f4` (head atual), com downgrade reversível.

### `regras_repasses`

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | |
| `profissional_id` | FK `profissionais.id` (RESTRICT), indexado | regra de um profissional em uma unidade |
| `unidade_id` | FK `unidades.id` (RESTRICT), indexado | |
| `tipo` | string | CHECK `IN ('percentual','fixo')` |
| `percentual` | integer, nullable | CHECK `percentual BETWEEN 1 AND 100` quando não nulo |
| `valor_fixo_centavos` | integer, nullable | CHECK `> 0` quando não nulo |
| `vigencia_inicio` | date, não nulo | |
| `vigencia_fim` | date, nullable | null = sem fim; CHECK `vigencia_fim IS NULL OR vigencia_fim >= vigencia_inicio` |
| `criado_em` / `atualizado_em` | timestamp com fuso | `now()` do banco / preenchido na edição |

CHECK de exclusividade do tipo: `(tipo = 'percentual') = (percentual IS NOT NULL)` e
`(tipo = 'fixo') = (valor_fixo_centavos IS NOT NULL)` — exatamente um dos dois valores.

### `repasses`

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | |
| `consulta_id` | FK `consultas.id` (CASCADE), **único** | idempotência: no máximo um repasse por consulta |
| `profissional_id` / `unidade_id` | FK, não nulos | copiados da consulta na geração (consulta de isolamento e filtros) |
| `regra_id` | FK `regras_repasses.id` (RESTRICT) | regra aplicada (nunca excluída — RN de histórico) |
| `valor_recebido_centavos` | integer, CHECK `>= 0` | snapshot do valor do pagamento |
| `tipo_aplicado` | string, CHECK `IN ('percentual','fixo')` | snapshot do tipo da regra |
| `percentual_aplicado` | integer, nullable | snapshot quando percentual |
| `valor_fixo_aplicado_centavos` | integer, nullable | snapshot quando fixo |
| `valor_repasse_centavos` | integer, CHECK `>= 0` | valor calculado (nunca reescrito) |
| `situacao` | string, CHECK `IN ('pendente','liquidado','cancelado')` | |
| `criado_em` | timestamp com fuso, indexado | momento da geração |
| `liquidado_em` | timestamp com fuso, nullable | momento da liquidação |
| `liquidado_por_id` | FK `usuarios.id` (SET NULL), nullable | responsável (admin) |
| `liquidado_valor_centavos` | integer, nullable | valor liquidado (sempre igual a `valor_repasse_centavos`; gravado como registro) |
| `cancelado_em` | timestamp com fuso, nullable | momento do cancelamento por estorno |

Índices: `(profissional_id, criado_em)`, `(unidade_id, criado_em)`, `(situacao)`.

### `ajustes_repasses`

Débitos/ajustes decorrentes de estorno após liquidação. Não apaga nem altera o repasse original.

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | |
| `repasse_id` | FK `repasses.id` (RESTRICT), indexado | repasse liquidado de origem |
| `tipo` | string | CHECK `IN ('debito_estorno')` (único tipo do MVP) |
| `valor_centavos` | integer, CHECK `> 0` | valor a recuperar do profissional |
| `situacao` | string | CHECK `IN ('pendente','compensado')` |
| `motivo` | string | contexto objetivo (ex.: estorno do pagamento) |
| `criado_em` | timestamp com fuso | |
| `compensado_em` | timestamp com fuso, nullable | quando o admin registra a recuperação |
| `compensado_por_id` | FK `usuarios.id` (SET NULL), nullable | responsável pela compensação |

## 4. Regras de negócio

### Regras (configuração)

- **RR1** — Regra exige profissional ativo e unidade ativa; admin cria e edita. `tipo='percentual'`
  exige `percentual` inteiro de 1 a 100; `tipo='fixo'` exige `valor_fixo_centavos > 0`; exatamente
  um dos dois (422 caso contrário).
- **RR2** — Vigência: `vigencia_inicio` obrigatória; `vigencia_fim` opcional (null = sem fim) e,
  quando presente, `>= vigencia_inicio` (422 caso contrário).
- **RR3** — Sem conflito: para a mesma dupla (profissional, unidade), vigências não podem se
  sobrepor (inclusive nas bordas; fim nulo conta como infinito). Conflito → 409. A validação é
  feita no serviço (transacional), pois o MVP não adiciona extensões ao PostgreSQL.
- **RR4** — Histórico: regras nunca são excluídas. Edição altera apenas cálculos futuros — o
  repasse já gerado guarda snapshot (RG4) e não é recalculado.

### Geração automática

- **RG1** — Um repasse é gerado quando a consulta tem `status = 'realizada'`,
  `forma_pagamento = 'particular'` e o pagamento existe com `status = 'pago'`. A geração é
  disparada em dois pontos: na **finalização do atendimento** (pagamento já pago) e na
  **confirmação do pagamento** (consulta já realizada) — funciona nas duas ordens. A unicidade
  de `consulta_id` + `INSERT ... ON CONFLICT DO NOTHING` garante idempotência (nunca há
  duplicidade para a mesma consulta).
- **RG2** — Regra aplicada: a regra da dupla (profissional, unidade) vigente na **data da
  consulta** (`consultas.inicio` no fuso da aplicação). Sem regra vigente → nenhum repasse é
  gerado (não é erro).
- **RG3** — Cálculo inteiro em centavos, sem float:
  - percentual: `valor_repasse = (valor_recebido × percentual + 50) // 100` (arredonda metade
    para cima);
  - fixo: `valor_repasse = min(valor_fixo_centavos, valor_recebido)` (o repasse nunca excede o
    valor recebido).
- **RG4** — Snapshot imutável: `valor_recebido_centavos`, `regra_id`, `tipo_aplicado`,
  `percentual_aplicado`/`valor_fixo_aplicado_centavos` e `valor_repasse_centavos` são gravados na
  geração; edição posterior da regra ou do pagamento não altera o repasse.
- **RG5** — Auditoria `repasse.gerar` com responsável **sistema**, na mesma transação (RN1 da
  trilha de auditoria).

### Estornos

- **RE1** — Estorno de pagamento cujo repasse está `pendente`: o repasse passa a `cancelado`
  (grava `cancelado_em`) e o histórico de geração permanece. Auditoria `repasse.cancelar`
  (sistema), mesma transação.
- **RE2** — Estorno de pagamento cujo repasse está `liquidado`: o repasse **permanece**
  `liquidado` (histórico financeiro intacto) e é criado um `ajustes_repasses` `debito_estorno`
  com `valor_centavos = valor_repasse_centavos` e situação `pendente` — o valor volta a ser
  devido pela clínica ao caixa e fica registrado como débito do profissional. Auditoria
  `ajuste_repasse.criar` (sistema), mesma transação. Nada é apagado nem alterado retroativamente.
- **RE3** — Estorno sem repasse (consulta não realizada, convênio, sem pagamento) não faz nada
  neste módulo. Um repasse `cancelado` não é reativado.
- **RE4** — Sem duplicidade: a unicidade de `consulta_id` impede um segundo repasse para a mesma
  consulta; um débito é criado uma única vez por repasse (verificado pelo vínculo repasse_id ×
  tipo no serviço).

### Liquidação e compensação

- **RL1** — Somente admin liquida; somente repasse `pendente` → `liquidado`. Grava `liquidado_em`
  (agora), `liquidado_por_id` (responsável) e `liquidado_valor_centavos` (= `valor_repasse_centavos`).
  Auditoria `repasse.liquidar` na mesma transação. Não há transferência bancária real (MVP).
- **RL2** — Imutabilidade: `liquidado` não volta a `pendente` nem é cancelado; estorno posterior
  segue RE2 (débito). `cancelado` não pode ser liquidado (422).
- **RL3** — Compensação de ajuste: admin marca `debito_estorno` `pendente` → `compensado`
  (grava `compensado_em` e `compensado_por_id`). Auditoria `ajuste_repasse.compensar`. Não há
  transição inversa.

### Consultas

- **RQ1** — Listagem admin com filtros `data_inicio`/`data_fim` (obrigatórios, por `criado_em` do
  repasse no fuso da aplicação, período fechado como no relatório financeiro), `profissional_id`,
  `unidade_id` e `situacao`; paginação no padrão do projeto (máx. 100), do mais recente para o
  mais antigo. `unidade_id`/`profissional_id` informados precisam existir/estar ativos (422/404).
- **RQ2** — Resumo por profissional no período (mesmos filtros de período/unidade/profissional):
  por profissional, totais em centavos de `pendente`, `liquidado` e `cancelado`, quantidade de
  repasses e total de débitos pendentes (ajustes `pendente` do período). Agregações no banco
  (padrão do relatório financeiro), sem carregar linhas para a memória.
- **RQ3** — Detalhe do repasse (admin e, para o próprio, o profissional): snapshots do cálculo
  (valor recebido, regra, tipo, percentual/fixo, valor), situação, datas de geração/liquidação/
  cancelamento, responsável pela liquidação, e a consulta relacionada (id, data/hora, tipo de
  consulta, profissional, unidade e forma do pagamento). **Sem dados pessoais de paciente**
  (nenhum nome, CPF, e-mail ou id de paciente) — apenas o necessário para a rastreabilidade
  financeira.
- **RQ4** — Extrato do profissional: o `profissional` vem **sempre** do usuário autenticado
  (tabela `profissionais.usuario_id`), nunca de parâmetro do cliente; repasses de outros
  profissionais são inacessíveis (o filtro do servidor ignora/recusa qualquer id vindo da
  requisição). Lista com `data_inicio`/`data_fim` (obrigatórios) + totais gerais: soma
  `pendente`, soma `liquidado` (valores pagos ao profissional) e débitos pendentes de ajustes.
- **RQ5** — Fechamento mensal (admin): o resumo de RQ2 com período de um mês é o fechamento
  mensal; o CSV exporta o mesmo conjunto filtrado (frontend, padrão do financeiro: BOM, `;`,
  aspas, valores em reais).

### Permissões

- **RP1** — Regras (CRUD), lista, resumo, liquidação e compensação: **admin**. Extrato:
  **profissional** (somente o próprio). **Recepção não acessa dados financeiros de repasses**
  (403 em todas as rotas do módulo). Paciente: 403. Sem autenticação: 401.
- **RP2** — O servidor nunca usa id de profissional/unidade vindo do cliente para autorizar:
  o acesso do profissional é derivado do token; os filtros de admin são opcionais e validados.

### Auditoria

Eventos (entidade `regra_repasse`, `repasse` ou `ajuste_repasse`), no módulo existente, mesma
transação, detalhes objetivos (ids, valores em centavos, tipo, percentual; nunca dados de
paciente, cartão ou anotações clínicas):

| Operação | Ação | Entidade | Responsável |
|---|---|---|---|
| Criar regra | `regra_repasse.criar` | `regra_repasse` | admin |
| Editar regra | `regra_repasse.editar` | `regra_repasse` | admin |
| Geração automática | `repasse.gerar` | `repasse` | sistema |
| Cancelamento por estorno (RE1) | `repasse.cancelar` | `repasse` | sistema |
| Débito por estorno pós-liquidação (RE2) | `ajuste_repasse.criar` | `ajuste_repasse` | sistema |
| Liquidação | `repasse.liquidar` | `repasse` | admin |
| Compensação de débito | `ajuste_repasse.compensar` | `ajuste_repasse` | admin |

Unidade relacionada: a unidade da consulta (eventos de repasse/ajuste) ou a unidade da regra.

## 5. Backend

Módulo `app/repasses` (`{models,schemas,service,router}.py`), prefixo `/api`. Hooks no serviço
existente: `atendimento.service.finalizar` e `convenios.service.confirmar_pagamento` chamam a
geração; `agendamento.service._estornar_pagamento` chama o tratamento de estorno (RE1/RE2).
Valores sempre inteiros (centavos); datas UTC no banco e filtros em `America/Sao_Paulo`.

| Método | Rota | Perfil | Descrição |
|---|---|---|---|
| GET | `/repasses/regras` | admin | regras com filtros `profissional_id`, `unidade_id` (opcionais) |
| POST | `/repasses/regras` | admin | criar regra (RR1–RR3) |
| PATCH | `/repasses/regras/{regra_id}` | admin | editar regra (RR1–RR4) |
| GET | `/repasses` | admin | lista paginada com filtros (RQ1) |
| GET | `/repasses/resumo` | admin | resumo por profissional no período (RQ2) |
| GET | `/repasses/{repasses_id}` | admin | detalhe com cálculo e consulta (RQ3) |
| POST | `/repasses/{repasses_id}/liquidar` | admin | pendente → liquidado (RL1–RL2) |
| GET | `/repasses/ajustes` | admin | débitos/ajustes (filtros período, profissional, situação) |
| POST | `/repasses/ajustes/{ajuste_id}/compensar` | admin | pendente → compensado (RL3) |
| GET | `/repasses/minhas` | profissional | extrato: lista dos próprios repasses (RQ4) |
| GET | `/repasses/minhas/resumo` | profissional | totais pendente/liquidado e débitos pendentes (RQ4) |
| GET | `/repasses/minhas/{repasses_id}` | profissional | detalhe do próprio repasse (RQ3) |

Respostas em centavos; sem dados pessoais de pacientes (RQ3/RQ4).

## 6. Frontend

Feature `src/frontend/src/features/repasses/`, integrada ao design system atual (estados de
carregamento, erro e vazio; responsiva; acessível):

- **`/repasses`** (admin, menu "Repasses"), página com abas no padrão de `/relatorios`:
  - **Visão geral**: filtros (período com padrão de 29 dias, profissional, unidade, situação),
    cards do resumo (pendente/liquidado/cancelado), tabela de repasses com ação "Liquidar"
    (confirmação) e "Detalhe" (mostra o cálculo e a consulta), resumo por profissional
    (fechamento mensal do período) e exportação CSV.
  - **Ajustes**: débitos pendentes com ação "Compensar" (confirmação) e filtros.
  - **Regras**: criação (profissional, unidade, tipo, percentual/fixo, vigências) e edição;
    conflito de vigência e erros de validação exibidos.
- **`/meus-repasses`** (profissional, menu "Meus repasses"): cards de totais (pendente, liquidado,
  débitos pendentes), extrato com filtro de período, detalhe do cálculo e exportação CSV.
- CSV no padrão do financeiro (BOM, `;`, aspas, valores em reais).

## 7. Critérios de aceitação

1. Admin cria regra percentual e fixa (com validações RR1); profissional/recepção/paciente não
   criam (403); regra com vigência sobreposta à existente → 409; início > fim → 422.
2. Edição de regra altera apenas cálculos futuros: repasse gerado antes mantém o snapshot
   original (RG4) e a auditoria registra `regra_repasse.editar`.
3. Consulta realizada com pagamento pago gera repasse com o valor correto — percentual com
   arredondamento e fixo limitado ao recebido — na finalização e na confirmação do pagamento,
   nas duas ordens (pagamento antes e depois da finalização), sem duplicidade (RG1–RG3).
4. Regra vigente é escolhida pela data da consulta; sem regra vigente nada é gerado; regra com
   vigência fora da data da consulta não se aplica (RG2).
5. Estorno com repasse pendente cancela o repasse (RE1); estorno com repasse liquidado preserva
   a liquidação e cria débito pendente (RE2); estorno sem repasse não altera nada (RE3).
6. Liquidação: admin liquida pendente (grava data, valor e responsável); liquidado/cancelado não
   são liquidáveis (422); profissional/recepção recebem 403 (RL1–RL2).
7. Compensação de débito: admin compensa pendente; repetir compensação → 422 (RL3).
8. Listagem filtra por período (criado_em), profissional, unidade e situação; resumo por
   profissional soma pendente/liquidado/cancelado e débitos pendentes, tudo em centavos e sem
   dados de paciente; paginação funciona (RQ1–RQ3, RQ5).
9. Extrato do profissional mostra somente os repasses do usuário autenticado — passar
   `profissional_id` de terceiro não revela nada; recepção e paciente recebem 403 em todas as
   rotas; sem autenticação, 401 (RP1–RP2, RQ4).
10. Geração, cancelamento, ajuste e liquidação gravam auditoria na mesma transação (RG5, RE1,
    RE2, RL1, RL3, RA1) — uma operação que falha não deixa registro.
11. Migração Alembic aplica do zero e reverte; constraints e unicidade presentes no banco.
12. Frontend: páginas admin (regras, visão geral com liquidação/detalhe/CSV, ajustes) e extrato
    do profissional renderizam, filtram, exportam CSV e exibem estados de carregamento, erro e
    vazio; menu ganha "Repasses" (admin) e "Meus repasses" (profissional).

Critérios 1–11: testes de backend. Critério 12: testes de frontend.
