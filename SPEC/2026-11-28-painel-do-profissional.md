# Painel do profissional (2026-11-28)

## O quê e por quê
O profissional autenticado precisa de uma visão rápida do próprio desempenho:
quantas consultas atendeu, faltas, cancelamentos, nota média e as avaliações
recentes — sem depender do administrador nem ver dados de terceiros.

## Contexto e substituição
Esta spec detalha o MVP do painel implementado no commit `a1d0a6b`
(painel-profissional: indicadores, evolução diária e avaliações). Ela substitui
o item "Profissional vê um painel próprio só com os números dele" de
`SPEC/2026-09-30-painel-e-relatorios.md`, que era uma única linha sem definições.

**Nota de conformidade:** esta spec foi registrada *após* o commit do código
(2026-11-28), portanto não atende ao critério "spec commitada antes do código";
é um registro retroativo do comportamento efetivamente implementado.

## Escopo
- Um endpoint de leitura: `GET /api/painel-profissional`.
- Uma página "Meu painel" em `/painel-profissional`, no menu exclusivo do
  profissional, com atalhos para Minha Agenda e Disponibilidade.
- Sem alterações em menus, rotas ou permissões de admin, recepção e paciente.

## Regras de negócio
- **Janela**: últimos 30 dias civis — [00:00 de hoje−29, 00:00 de amanhã) no
  fuso `America/Sao_Paulo` (hoje = relógio da aplicação).
- **Data considerada**: a data da consulta (`inicio`) para os indicadores de
  consultas; a data da avaliação (`criado_em`) para nota média e quantidade.
- **Status**: realizadas = `realizada`; canceladas = `cancelada_paciente` +
  `cancelada_clinica`; faltas = `faltou`; os demais status entram no total.
- **Taxa de comparecimento** = realizadas ÷ (realizadas + faltas), percentual
  com 1 casa decimal; `null` quando o denominador é zero.
- **Nota média** = média das avaliações da janela, arredondada para 1 casa no
  banco; `null` sem avaliações. **Quantidade de avaliações** = contagem na
  mesma janela.
- **Evolução diária**: consultas realizadas por dia, com os 30 dias da janela
  preenchidos (dias vazios zerados).
- **Avaliações recentes**: até 5, as mais recentes de todos os tempos
  (ordenação por `criado_em` desc, `id` desc), apenas `id`, `nota`,
  `comentario` e `criado_em` — anônimas (sem paciente, sem consulta).
- Agregações no banco (GROUP BY por status e por dia; AVG/COUNT das
  avaliações); sem carregar consultas para a memória e sem N+1.

## Permissões e segurança
- Identificação do profissional **exclusivamente pela sessão autenticada**
  (`Profissional.usuario_id == usuario.id`); não existe parâmetro
  `profissional_id` — dados de outro profissional são inacessíveis.
- Apenas o perfil `profissional`; admin, recepção e paciente recebem 403;
  sem autenticação, 401.
- Usuário com perfil `profissional` sem cadastro correspondente: 404.
- Nenhum dado pessoal de paciente é retornado.

## Endpoints
- `GET /api/painel-profissional` → `PainelOut`:
  - `nome` (string) — nome do profissional, para a saudação;
  - `indicadores` — `total`, `realizadas`, `canceladas`, `faltas`,
    `taxa_comparecimento` (float | null), `nota_media` (float | null),
    `total_avaliacoes`;
  - `por_dia` — lista de `{data, realizadas}` (30 itens);
  - `avaliacoes_recentes` — lista de `{id, nota, comentario, criado_em}`
    (máximo 5).

## Critérios de aceitação
1. Indicadores calculados sobre os últimos 30 dias pela data da consulta,
   ignorando consultas fora da janela.
2. Taxa de comparecimento = realizadas ÷ (realizadas + faltas); sem divisão
   por zero (null quando não há denominador).
3. Nota média e quantidade de avaliações consideram apenas avaliações da
   janela; sem avaliações, `null`/0.
4. Evolução diária com exatamente 30 dias, realizadas por dia, dias vazios
   zerados.
5. Avaliações recentes: no máximo 5, mais recentes primeiro, sem nenhum dado
   que identifique o paciente.
6. O painel mostra apenas os dados do profissional da sessão, mesmo passando
   `profissional_id` na query.
7. Admin, recepção e paciente recebem 403; sem token, 401.
8. Profissional sem consultas e sem avaliações recebe zeros/`null`/listas
   vazias (sem erro).
9. A página renderiza saudação, cards, gráfico, avaliações recentes, atalhos
   e estados de carregamento, erro e ausência de dados.

## Fora do escopo
- Taxa de ocupação, receita, comparativos, relatórios administrativos,
  auditoria e exportações (ver `SPEC/2026-09-30-painel-e-relatorios.md`).
- Janela configurável ou filtros no painel do profissional.
- Biblioteca de gráficos: o gráfico usa a solução CSS existente no projeto.
- Bloqueio por profissional desativado (comportamento igual ao de
  "Minhas avaliações").
