# Convênios e pagamento — MVP (2026-11-28)

Complementa [`2026-09-30-convenios-e-pagamento.md`](2026-09-30-convenios-e-pagamento.md), que define
o "o quê" e continua sendo a fonte de verdade; esta spec detalha o MVP implementável sobre a base
atual (modelo, endpoints, permissões e regras de validação) e registra as decisões de escopo. Não
altera a spec histórica.

## Escopo do MVP

1. **Convênios**: cadastro pelo admin (nome, código ANS de 6 dígitos) e planos por convênio;
   associação de convênios a unidades e a profissionais.
2. **Carteirinhas**: o paciente cadastra suas carteirinhas (convênio, plano, número, validade) e
   pode editá-las ou desativá-las; a recepção/admin pode listar as carteirinhas de um paciente.
3. **Agendamento**:
   - particular: escolha da forma (cartão, Pix ou dinheiro) com pagamento simulado registrado;
   - convênio: escolha da carteirinha, com validação de compatibilidade (422 com o motivo);
   - consulta por convênio grava `preco_centavos = 0` (não há cobrança ao paciente).
4. **Pagamentos**: registro com status `pendente`, `pago` ou `estornado`; confirmação pela
   recepção (Pix e dinheiro); estorno automático nos cancelamentos.
5. **Caixa do dia**: para recepção/admin por unidade — total recebido por forma de pagamento e
   lista de pendentes com código Pix.

### Fora do escopo
Além do que a spec histórica já exclui (gateway real, nota fiscal, guia TISS): faturamento ao
convênio, parcelamento, cobrança recorrente, estorno manual e baixa parcial de pagamentos.

## Modelo de dados

Todas as tabelas novas são criadas por uma migração Alembic após `a9c8b7d6e5f4` (head atual).

| Tabela | Colunas | Observações |
|---|---|---|
| `convenios` | id, nome, nome_busca, codigo_ans (String(6)), ativo, criado_em | `codigo_ans` único; `nome_busca` indexado e único |
| `planos_convenio` | id, convenio_id (FK CASCADE), nome, nome_busca, ativo, criado_em | único (convenio_id, nome_busca) |
| `convenio_unidade` | convenio_id, unidade_id (PK composta, FK CASCADE) | associação convênio ↔ unidade |
| `profissional_convenio` | profissional_id, convenio_id (PK composta, FK CASCADE) | associação convênio ↔ profissional |
| `carteirinhas` | id, paciente_id (FK usuarios CASCADE), convenio_id, plano_id, numero (String(30)), validade (Date), ativa, criado_em | único (paciente_id, numero) |
| `pagamentos` | id, consulta_id (FK CASCADE, único), forma, status, valor_centavos, codigo_pix (nullable), criado_em, pago_em, estornado_em | CHECK `forma IN ('cartao','pix','dinheiro')`, `status IN ('pendente','pago','estornado')`, `valor_centavos >= 0` |
| `consultas` (alterada) | + carteirinha_id (FK carteirinhas, nullable, ON DELETE SET NULL) | CHECK `forma_pagamento IN ('particular','convenio')` |

## Permissões

- **Admin**: CRUD de convênios, planos e associações; confirmar pagamentos; caixa do dia.
- **Recepção**: listar convênios (e detalhes com planos); listar carteirinhas de um paciente;
  confirmar pagamentos e ver o caixa **apenas das unidades às quais está vinculada**.
- **Profissional**: listar convênios (somente leitura, para saber o que aceita).
- **Paciente**: listar convênios; CRUD das próprias carteirinhas (não acessa as de outros);
  vê a situação do pagamento e o código Pix das próprias consultas.
- Qualquer usuário autenticado lista convênios/planos.

## Regras de negócio

- **RN1** — Código ANS: exatamente 6 dígitos, único entre convênios (incluindo edição).
- **RN2** — Nome de convênio único (por nome normalizado); plano único por convênio (nome normalizado).
- **RN3** — Carteirinha: número único por paciente; `validade` obrigatória; plano precisa pertencer
  ao convênio escolhido.
- **RN4** — Agendamento por convênio exige, nesta ordem, com 422 e motivo específico:
  1. carteirinha do próprio paciente e ativa; 2. validade >= dia local da consulta;
  3. convênio ativo; 4. plano ativo; 5. profissional aceita o convênio; 6. unidade aceita o convênio.
- **RN5** — Valor: sempre calculado pelo backend a partir de `tipos_consulta.preco_centavos`;
  o frontend nunca envia valor. Para convênio, `preco_centavos = 0`.
- **RN6** — Cartão: o pedido informa apenas os 4 últimos dígitos (`cartao_final`); nunca se
  armazena número de cartão. Final `0000` → 422 (recusado); senão aprovado na hora (`pago`).
- **RN7** — Pix: código fictício gerado pelo backend (`00020126...`) no agendamento; fica
  `pendente` e vira `pago` quando a recepção confirma.
- **RN8** — Dinheiro: `pendente` no agendamento; `pago` quando a recepção confirma.
- **RN9** — Particular sem `detalhe_pagamento` informado assume dinheiro (compatibilidade com
  clientes antigos).
- **RN10** — Estorno: cancelamento pelo paciente (só possível com > 24 h) ou pela clínica estorna
  o pagamento (`estornado`, preservando `pago_em`). Remarcação estorna o pagamento da consulta
  original e cria um novo para a nova consulta, herdando a forma (cartão reaprovado na hora).
- **RN11** — Consulta por convênio não gera pagamento.
- **RN12** — Caixa do dia: por unidade e dia local — total por forma dos pagamentos com `pago_em`
  no dia e lista de pendentes das consultas do dia; recepção sem vínculo com a unidade → 403.

## Endpoints

| Método | Rota | Perfil | Descrição |
|---|---|---|---|
| GET | `/convenios` | autenticado | lista paginada (q/ordem como no admin) |
| GET | `/convenios/{id}` | autenticado | detalhe com planos, unidades e profissionais |
| POST/PATCH | `/convenios` · `/convenios/{id}` | admin | criar/editar (nome, codigo_ans, ativo) |
| POST/PATCH | `/convenios/{id}/planos` · `/planos/{plano_id}` | admin | criar/editar plano (nome, ativo) |
| POST/DELETE | `/convenios/{id}/unidades` · `/convenios/{id}/unidades/{unidade_id}` | admin | associar/desassociar unidade |
| POST/DELETE | `/convenios/{id}/profissionais` · `/convenios/{id}/profissionais/{profissional_id}` | admin | associar/desassociar profissional |
| GET/POST | `/carteirinhas` | paciente | próprias; criar (convênio, plano, número, validade) |
| PATCH | `/carteirinhas/{id}` | paciente | editar número/validade/ativa (só as próprias) |
| GET | `/pacientes/{paciente_id}/carteirinhas` | recepção/admin | carteirinhas ativas de um paciente |
| GET | `/pagamentos/caixa?data&unidade_id` | recepção/admin | caixa do dia (RN12) |
| POST | `/pagamentos/{pagamento_id}/confirmar` | recepção/admin | pendente → pago (recepção da unidade da consulta) |

`POST /consultas` passa a aceitar `forma_pagamento ∈ {'particular','convenio'}`,
`detalhe_pagamento ∈ {'cartao','pix','dinheiro'}`, `cartao_final` (4 dígitos) e `carteirinha_id`.
`ConsultaOut` ganha `pagamento` (forma, status, valor, codigo_pix) e `carteirinha` (convênio/plano).

## Frontend

- `/admin/convenios` (admin): CRUD de convênios e planos; associação a unidades e profissionais.
- `/meus-convenios` (paciente): carteirinhas (listar, criar, editar, desativar).
- `/caixa` (recepção/admin): caixa do dia — totais por forma e pendentes com confirmação.
- `ConfirmarAgendamento` (paciente) e `AgendarRecepcao` (recepção): escolha da forma de pagamento
  (particular com cartão/Pix/dinheiro, ou convênio com carteirinha) antes de confirmar.
- `MinhasConsultas`: mostra situação do pagamento e o código Pix quando pendente.
- Menu: novos itens por perfil. Reuso do design system; estados de carregamento, erro e vazio.

## Seed e migração

- Migração Alembic única (`a1b2c3d4e5f6`, após `a9c8b7d6e5f4`) criando as 6 estruturas novas e alterando
  `consultas`; downgrade reversível.
- Seed de demonstração: 2 convênios com planos, associações a unidades/profissionais e uma
  carteirinha para o paciente demo.

## Critérios de aceitação (testes)

1. Admin cria/edita convênio (ANS com 6 dígitos únicos); recepção/paciente não criam (403).
2. Admin cria plano e associa/desassocia unidades e profissionais; detalhe do convênio reflete.
3. Paciente cria, lista, edita e desativa as próprias carteirinhas; não acessa as de outros.
4. Agendamento por convênio valida carteirinha do paciente/ativa/validade, convênio e plano
   ativos, aceitação do profissional e da unidade — cada falha com 422 e motivo.
5. Agendamento particular registra pagamento: cartão aprovado (`pago`), cartão `0000` recusado
   (422), Pix `pendente` com código, dinheiro `pendente`; particular sem detalhe vira dinheiro.
6. Cancelamento pelo paciente (> 24 h) e pela clínica estornam o pagamento; remarcação estorna
   a original e cria novo pagamento herdando a forma.
7. Recepção confirma Pix/dinheiro apenas nas unidades vinculadas (403 fora); caixa do dia traz
   totais por forma e pendentes.
8. Migração aplica do zero e reverte; constraints presentes no banco.
9. Frontend: AdminConvenios, MeusConvenios e CaixaDoDia renderizam, criam/confirmam e exibem
   estados de erro/vazio; agendamento envia forma/carteirinha/pagamento.
