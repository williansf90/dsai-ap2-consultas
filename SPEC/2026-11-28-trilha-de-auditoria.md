# Trilha de Auditoria — MVP (2026-11-28)

Registro de ações sensíveis com consulta administrativa e isolamento por unidade.
Complementa `SPEC/2026-09-30-painel-e-relatorios.md`, que prevê o "Registro de auditoria"
(autor, data e dados antes/depois, com filtros para o admin); esta spec define o "como"
do MVP: modelo, eventos auditados, permissões, endpoint e tela.

## 1. Escopo

### Eventos auditados

| Operação | Ação registrada | Entidade | Unidade relacionada | Responsável |
|---|---|---|---|---|
| Cadastro de convênio | `convenio.criar` | `convenio` | — | admin |
| Edição de convênio | `convenio.editar` | `convenio` | — | admin |
| Desativação de convênio (ativo → false) | `convenio.desativar` | `convenio` | — | admin |
| Cadastro de plano | `plano.criar` | `plano` | — | admin |
| Edição de plano | `plano.editar` | `plano` | — | admin |
| Associação convênio ↔ unidade | `convenio.associar_unidade` | `convenio` | a unidade associada | admin |
| Desassociação convênio ↔ unidade | `convenio.desassociar_unidade` | `convenio` | a unidade desassociada | admin |
| Associação convênio ↔ profissional | `convenio.associar_profissional` | `convenio` | — | admin |
| Desassociação convênio ↔ profissional | `convenio.desassociar_profissional` | `convenio` | — | admin |
| Confirmação de pagamento | `pagamento.confirmar` | `pagamento` | unidade da consulta | recepção/admin |
| Estorno de pagamento (automático no cancelamento/remarcação, RN10 de convênios) | `pagamento.estornar` | `pagamento` | unidade da consulta | **sistema** |
| Cancelamento de consulta | `consulta.cancelar` | `consulta` | unidade da consulta | paciente/recepção/admin |
| Remarcação de consulta | `consulta.remarcar` | `consulta` | unidade da consulta original | paciente/recepção/admin |
| Check-in de paciente | `consulta.check_in` | `consulta` | unidade da consulta | paciente/recepção/admin |
| Finalização de atendimento | `consulta.finalizar` | `consulta` | unidade da consulta | profissional |
| Registro de falta | `consulta.faltou` | `consulta` | unidade da consulta | recepção/admin |

### Fora do escopo (ficam para evolução, sem alterar specs históricas)

- Auditoria de criar/desativar profissional, ocultar avaliação e demais ações administrativas
  previstas em `2026-09-30-painel-e-relatorios.md`.
- Auditoria de "chamar paciente", carteirinhas, lista de espera, login.
- Exportação (CSV/PDF), retenção/expurgo de registros antigos, snapshots antes/depois completos.

## 2. Modelo de dados

Tabela `registros_auditoria` (migração Alembic, com downgrade):

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | |
| `usuario_id` | FK `usuarios.id` ON DELETE SET NULL, nullable | null = operação automática (sistema) |
| `perfil` | string | snapshot do perfil no momento; `sistema` quando automático. CHECK `IN ('paciente','profissional','recepcao','admin','sistema')` |
| `acao` | string | nome da ação (tabela acima) |
| `entidade` | string | tipo da entidade afetada (`convenio`, `plano`, `pagamento`, `consulta`) |
| `entidade_id` | integer, nullable | identificador da entidade |
| `unidade_id` | FK `unidades.id` ON DELETE SET NULL, nullable | unidade relacionada, quando aplicável |
| `detalhes` | JSONB | detalhes objetivos (ver RN3) |
| `criado_em` | timestamp com fuso | `now()` do banco, indexado |

Índices: `criado_em` (desc), `acao`, `entidade`, `unidade_id`, `usuario_id`.

## 3. Regras de negócio

- **RN1 — Mesma transação.** O registro é gravado na mesma transação da operação auditada;
  se a operação falha e sofre rollback, o registro não persiste.
- **RN2 — Imutável.** Registros não podem ser editados nem excluídos por nenhum endpoint da
  aplicação (só leitura). Sem rotas POST/PATCH/DELETE em `/auditoria`.
- **RN3 — Detalhes objetivos, sem dados sensíveis.** `detalhes` contém apenas o necessário
  para rastreabilidade: ids (entidade, paciente, profissional, consulta, unidade), nomes de
  convênio/plano, valor em centavos, forma de pagamento, status e horário relevantes.
  **Nunca** senhas, tokens, dados de cartão, anotações clínicas ou snapshots completos de
  pacientes/consultas.
- **RN4 — Responsável.** Usuário autenticado que executou a operação (id + perfil no momento).
  Operações automáticas (estorno decorrente de cancelamento/remarcação) registram
  `usuario_id = NULL` e `perfil = 'sistema'`.
- **RN5 — Isolamento por unidade na consulta.** Admin consulta todas as unidades; recepção
  consulta somente registros das unidades vinculadas a ela. O `unidade_id` vindo do cliente
  nunca autoriza a consulta: o servidor sempre restringe pela vinculação e rejeita (403)
  unidade não vinculada à recepção.
- **RN6 — Ordenação e paginação.** Registros do mais recente para o mais antigo; paginação
  no backend (padrão do projeto), no máximo 100 por página.
- **RN7 — Perfil preservado.** O `perfil` é gravado como snapshot; remover o usuário não
  apaga o registro nem a identificação do perfil responsável.

## 4. Consulta (backend)

### `GET /api/auditoria`

Filtros por query string: `data_inicio` e `data_fim` (obrigatórios, datas em
`America/Sao_Paulo`), `usuario_id` (responsável), `acao`, `unidade_id`, `entidade`;
`pagina` (padrão 1) e `por_pagina` (padrão 20, máx. 100).

Resposta paginada (`itens`, `total`, `pagina`, `paginas`); cada item:

```
{ id, usuario_id, usuario_nome, perfil, acao, entidade, entidade_id,
  unidade_id, unidade_nome, detalhes, criado_em }
```

Permissões: sem autenticação → 401; profissional e paciente → 403; admin → todas as
unidades; recepção → somente unidades vinculadas (filtro por `unidade_id` de unidade não
vinculada → 403).

### `GET /api/auditoria/usuarios`

Usuários ativos com perfil `admin` ou `recepcao` (id e nome), para o filtro de responsável.
Mesmas permissões do endpoint de consulta.

## 5. Tela

`/auditoria` (menu "Auditoria" do admin e da recepção; paciente e profissional não acessam):

- Filtros: data inicial e final (padrão: últimos 7 dias), usuário responsável, ação,
  unidade (admin: "Todas as unidades"; recepção: só as vinculadas) e entidade.
- Tabela: data e hora (`America/Sao_Paulo`), responsável e perfil, ação, entidade afetada
  (tipo + id), unidade e detalhes objetivos.
- Estados: carregamento (spinner), erro, vazio e paginação (componente padronizado).
- Usa o design system atual e permanece responsiva.

## 6. Critérios de aceitação

1. Cada operação da tabela de eventos gera exatamente um registro com ação, entidade,
   entidade_id, responsável, perfil e unidade corretos; operações automáticas registram
   responsável `sistema`.
2. Registro e operação compartilham a transação: uma remarcação que falha não deixa
   nenhum registro.
3. A consulta lista por página, do mais recente para o mais antigo, aplicando todos os
   filtros.
4. Admin vê registros de todas as unidades; recepção vê somente os das unidades
   vinculadas; passar uma unidade não vinculada como filtro retorna 403.
5. Profissional e paciente recebem 403; sem autenticação, 401.
6. Não existe endpoint que edite ou exclua registros (rotas de escrita retornam 405).
7. Detalhes não contêm anotação clínica, senha, token nem dados de cartão.
8. A migração Alembic aplica do zero e o downgrade remove a tabela.
9. A tela apresenta filtros, paginação, carregamento, erro e estado vazio; o menu inclui
   "Auditoria" para admin e recepção.

Critério 1–8: testes de backend (incluindo migração). Critério 9: testes de frontend.
