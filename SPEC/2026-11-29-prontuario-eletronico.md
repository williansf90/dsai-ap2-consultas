# Prontuário Eletrônico do Paciente (PEP) — MVP (2026-11-29)

Histórico clínico de consulta pelo profissional autenticado, com anotações de atendimento
protegidas pela política de visibilidade já existente e registro de acesso na trilha de
auditoria. Não altera specs históricas; complementa `SPEC/2026-09-30-check-in-e-atendimento.md`
(anotação do atendimento) e `SPEC/2026-11-28-trilha-de-auditoria.md` (novo evento auditado).

## 1. Objetivo

Permitir que o profissional autenticado consulte, antes ou durante o atendimento, o histórico
de consultas de um paciente — data, profissional, especialidade, unidade e tipo de consulta —
e leia as anotações clínicas apenas quando a política atual autorizar.

## 2. Escopo

### Incluído

- Histórico de consultas do paciente, do mais recente para o mais antigo, paginado no banco.
- Filtro por período (`data_inicio`/`data_fim`), datas em `America/Sao_Paulo`, aplicado sobre
  o início (`inicio`) da consulta; filtros opcionais e independentes.
- Todos os status aparecem no histórico (o status faz parte do contexto clínico:
  realizada, faltou, cancelada, etc.). A anotação só existe em consultas `realizada`.
- Detalhe de um atendimento com a anotação clínica, sob a política existente.
- Registro de cada consulta ao prontuário na trilha de auditoria.
- Página `/prontuario/pacientes/:pacienteId` na área do profissional e atalho
  "Ver prontuário" na agenda profissional.

### Fora do escopo (ficam para evolução, sem alterar specs históricas)

- Prontuário estruturado (CID, exames, prescrição, evolução) — já fora do escopo em
  `SPEC/2026-09-30-check-in-e-atendimento.md`.
- Editar, excluir ou criar anotações por este módulo.
- Acesso ao prontuário por recepção, admin ou paciente (neste MVP, nenhum dos três acessa).
- Item de menu próprio para o prontuário; o acesso é pelos atalhos da agenda.
- Atalho na fila da recepção: não se aplica, pois recepção/admin não têm acesso ao
  prontuário neste MVP (o atalho levaria a um 403).
- Exportação do prontuário, consentimento formal (LGPD) e retenção.

## 3. Regras de negócio

- **RN1 — Identificação pela sessão.** O profissional é identificado exclusivamente pela
  sessão autenticada; não existe parâmetro `profissional_id` e nenhum valor vindo do
  cliente altera a autorização.
- **RN2 — Política de visibilidade preservada.** A anotação de uma consulta é visível
  somente para o autor (usuário do profissional da consulta) e para profissionais que
  compartilham ao menos uma especialidade com o profissional da consulta — exatamente a
  regra implementada em `app/atendimento/service.py` (`anotacao()`), que passa a ter a
  checagem extraída em um único ponto (`anotacao_autorizada()`), reutilizado aqui. A regra
  não é ampliada nem restringida.
- **RN3 — Anotação no histórico.** O histórico nunca devolve o conteúdo da anotação;
  cada item traz `anotacao_autorizada` (booleano). O conteúdo só é devolvido no detalhe.
- **RN4 — Negação no detalhe.** Profissional sem autorização para a anotação de uma
  consulta recebe 403 no detalhe.
- **RN5 — Perfis.** Acesso exclusivo do perfil `profissional`. Paciente, recepção e admin
  recebem 403; sem autenticação, 401.
- **RN6 — Paciente.** O paciente do histórico é identificado pelo `paciente_id` da rota;
  usuário inexistente ou que não é paciente → 404. O histórico só contém consultas desse
  paciente; no detalhe, consulta de outro paciente → 404 (isolamento).
- **RN7 — Somente leitura.** O módulo não tem rotas de escrita; nenhuma leitura altera
  consultas, anotações ou qualquer outro dado. Sem nova migração (nenhuma tabela nova;
  apenas leitura de `consultas` e gravação em `registros_auditoria`, que já existe).
- **RN8 — Auditoria.** Cada GET do histórico ou do detalhe registra `prontuario.consultar`
  na trilha de auditoria existente, na mesma transação do pedido, com os padrões atuais
  (`app/auditoria/service.py`): responsável = usuário autenticado (id + snapshot do
  perfil), `entidade = "paciente"`, `entidade_id = paciente.id`, `unidade_id = NULL`
  (o prontuário atravessa unidades) e `detalhes` objetivos: `paciente_id`,
  `profissional_id` e, no detalhe, `consulta_id`. **Nunca** o conteúdo da anotação
  (RN3 da spec de auditoria). Detalhes de auditoria não contêm trecho clínico algum.
- **RN9 — Ordenação e paginação.** Itens do mais recente para o mais antigo
  (`inicio` desc, `id` desc), paginação no banco com o padrão do projeto
  (`app/core/paginacao.py`); `pagina` padrão 1, `por_pagina` padrão 10, máximo 50.
- **RN10 — Dados mínimos.** Cada item expõe apenas: id da consulta, `inicio`, `fim`,
  `status`, profissional (`id`, `nome`, `registro`), especialidade (`id`, `nome`, derivada
  do tipo de consulta), unidade (`id`, `nome`), tipo de consulta (`id`, `nome`) e
  `anotacao_autorizada`. A identificação do paciente no topo se limita a `id`, `nome` e
  `cpf` (sem e-mail, telefone ou data de nascimento).

## 4. Backend — módulo `prontuario`

Estrutura no padrão do projeto: `app/prontuario/{schemas,service,router}.py`
(sem `models.py` — nenhuma tabela nova).

### `GET /api/prontuario/pacientes/{paciente_id}`

Query string: `data_inicio` e `data_fim` (opcionais, datas em `America/Sao_Paulo`,
janela `[data_inicio 00:00, data_fim+1 00:00)` sobre `inicio`; `data_inicio > data_fim` →
422), `pagina` (padrão 1) e `por_pagina` (padrão 10, máx. 50).

Resposta:

```
{
  "paciente": { "id", "nome", "cpf" },
  "itens": [ { "consulta_id", "inicio", "fim", "status",
               "profissional": { "id", "nome", "registro" },
               "especialidade": { "id", "nome" },
               "unidade": { "id", "nome" },
               "tipo_consulta": { "id", "nome" },
               "anotacao_autorizada" } ],
  "total", "pagina", "paginas"
}
```

### `GET /api/prontuario/pacientes/{paciente_id}/consultas/{consulta_id}`

Detalhe de um atendimento: mesmos campos do item + `anotacao` (texto). Consulta de outro
paciente → 404. Anotação sem autorização (RN2) → 403.

Permissões dos dois endpoints: sem autenticação → 401; perfis paciente, recepção e admin
→ 403. Não há rotas POST/PATCH/DELETE no módulo (405 natural do framework).

## 5. Frontend

Rota `/prontuario/pacientes/:pacienteId` protegida para o perfil `profissional`
(sem mudanças em menus ou permissões de outros perfis).

- Cabeçalho com a identificação básica do paciente (nome e cpf).
- Linha do tempo de atendimentos: data e hora em `America/Sao_Paulo` (formatação
  compartilhada em `shared/datas`), status com o badge padrão, profissional e registro,
  especialidade, unidade e tipo de consulta.
- Detalhamento de cada atendimento (expandir/recolher): busca o detalhe na API e mostra a
  anotação quando autorizada; quando `anotacao_autorizada` é falso, mostra o estado de
  acesso negado sem chamar a API; erro 403 do detalhe também mostra acesso negado.
- Filtros por período (data inicial e final, opcionais) e paginação com o componente
  padronizado.
- Estados: carregamento (Spinner), erro, vazio (EstadoVazio) e acesso negado (mensagem
  padrão do perfil/API).
- Atalho "Ver prontuário" em cada consulta da agenda profissional
  (`/profissional/agenda`), apontando para `/prontuario/pacientes/:pacienteId`.
- Design system atual, responsividade e acessibilidade (labels, `role="alert"`).

## 6. Auditoria (integração)

Novo evento na trilha de auditoria (tabela e endpoints existentes; a spec de auditoria
não é alterada):

| Operação | Ação registrada | Entidade | Unidade relacionada | Responsável |
|---|---|---|---|---|
| Consulta ao prontuário (histórico) | `prontuario.consultar` | `paciente` | — | profissional |
| Consulta ao prontuário (detalhe) | `prontuario.consultar` | `paciente` | — | profissional |

`detalhes`: `{ paciente_id, profissional_id }` no histórico;
`{ paciente_id, profissional_id, consulta_id }` no detalhe. Sem conteúdo clínico.
A tela de Auditoria ganha apenas o rótulo do novo evento na lista existente.

## 7. Critérios de aceitação

1. O histórico lista somente as consultas do paciente da rota, do mais recente para o mais
   antigo, com data, profissional e registro, especialidade, unidade, tipo e status;
   paginação executada no banco (limit/offset) e `por_pagina` limitado a 50.
2. `data_inicio`/`data_fim` restringem pela data do início da consulta em
   `America/Sao_Paulo`; período invertido devolve 422.
3. O detalhe devolve a anotação para o autor (usuário do profissional da consulta) e para
   profissional de mesma especialidade; a checagem é a mesma implementação do endpoint
   `/consultas/{id}/anotacao` existente (sem duplicar a política).
4. Profissional sem autorização recebe 403 no detalhe; no histórico o item vem com
   `anotacao_autorizada = false` e nenhum conteúdo clínico.
5. Paciente, recepção e admin recebem 403 em todos os endpoints do módulo; sem
   autenticação, 401. O módulo ignora qualquer `profissional_id` enviado pelo cliente.
6. Detalhe de consulta de outro paciente devolve 404; o histórico não expõe consultas de
   outros pacientes.
7. O módulo é somente leitura: rotas de escrita não existem (405) e nenhum GET altera
   consultas ou anotações.
8. Cada GET registra `prontuario.consultar` na trilha de auditoria, com responsável
   (usuário e perfil), paciente consultado (`entidade`/`entidade_id`), `unidade_id` nulo
   e detalhes sem o conteúdo da anotação; o registro persiste na mesma transação do
   pedido.
9. Nenhuma migração nova é necessária; os testes de migração existentes continuam
   passando.
10. A página `/prontuario/pacientes/:pacienteId` (perfil profissional) apresenta
    identificação básica, linha do tempo, detalhamento com anotação autorizada, filtros
    por período, paginação e estados de carregamento, erro, vazio e acesso negado.
11. A agenda profissional tem o atalho "Ver prontuário" por consulta; menus e permissões
    de outros perfis não mudam.

Critérios 1–9: testes de backend. Critérios 10–11: testes de frontend.
