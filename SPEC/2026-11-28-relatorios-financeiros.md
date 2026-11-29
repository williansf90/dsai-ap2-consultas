# Relatórios Financeiros — MVP (2026-11-28)

Indicadores de caixa (recebimentos) por período, unidade, profissional e forma de
pagamento, integrados à página `/relatorios`. Complementa `SPEC/2026-09-30-painel-e-relatorios.md`
— que deixa "relatórios financeiros **contábeis**" fora do escopo: este MVP é um painel de
**caixa gerencial** sobre os pagamentos reais (`SPEC/2026-11-28-convenios-e-pagamento-mvp.md`),
não contabilidade (sem plano de contas, conciliação bancária ou DRE).

## 1. Objetivo

Responder "quanto entrou, quanto está pendente e quanto foi estornado" num período, com
recortes por unidade, profissional e forma de pagamento, para admin e recepção.

## 2. Escopo

### Fontes de dados

Tabela `pagamentos` (valor em centavos, `forma`, `status`, datas) ligada 1:1 à `consultas`
(`pagamentos.consulta_id` é único) e, por ela, a `unidades` e `profissionais`.

### Indicadores

| Indicador | Definição |
|---|---|
| Total recebido | soma de `valor_centavos` dos pagamentos efetivamente recebidos no período: `pago_em` no período e `status IN ('pago','estornado')` — o estorno altera o status do mesmo registro mas preserva `pago_em` (RN10 de convênios), então um pagamento estornado depois continua contando como recebido no período em que foi pago |
| Total pendente | soma de `valor_centavos` dos pagamentos com `status = 'pendente'` e `criado_em` no período (snapshot: pendências geradas no período que continuam sem pagar) |
| Total estornado | soma de `valor_centavos` das devoluções do período: `status = 'estornado'`, `estornado_em` no período e `pago_em` não nulo — estorno de pagamento que nunca foi pago (pendente cancelado) não é saída de caixa |
| Receita líquida | recebido − estornado |
| Quantidade por status | `pagos`: recebimentos no período (mesmo critério do recebido); `pendentes` (mesmo critério do pendente); `estornados`: devoluções no período (mesmo critério do estornado) |
| Por forma de pagamento | recebidos agrupados por `forma` (`cartao`, `pix`, `dinheiro`) |
| Por unidade | recebidos agrupados pela unidade da consulta |
| Por profissional | recebidos agrupados pelo profissional da consulta |
| Evolução financeira | série diária (fuso da aplicação) de recebido e estornado no período |

### Filtros

`data_inicio` e `data_fim` (obrigatórios), `unidade_id` e `profissional_id` (opcionais
para admin; unidade obrigatória para recepção).

## 3. Regras de negócio

- **RF1 — Recebido é dinheiro que entrou no período.** Conta como recebido o pagamento com
  `pago_em` no período e `status IN ('pago','estornado')`. O estorno altera o status do
  mesmo registro, mas preserva `pago_em` (RN10 de convênios); por isso o recebimento é
  reconstruído pela data de pagamento, e não pelo status atual. Pendentes nunca entram
  no total recebido nem na receita líquida.
- **RF2 — Estorno reduz a receita líquida apenas quando houve recebimento.** Estornado =
  `status = 'estornado'` com `estornado_em` no período e `pago_em` não nulo; estorno de
  pagamento que nunca foi pago (pendente cancelado) não é saída de caixa. Pagamento pago
  e estornado **no mesmo período**: entra no recebido e no estornado, com receita líquida
  zero. Pagamento pago em período anterior e estornado no atual: o período do pagamento
  mantém o recebido (+100) e o período atual registra a devolução (−100).
- **RF3 — Data que determina a inclusão no período.** Recebido: `pago_em`.
  Estornado: `estornado_em`. Pendente: `criado_em`. Datas comparadas em
  `America/Sao_Paulo`, período fechado `[00:00 de data_inicio, 00:00 do dia seguinte a
  data_fim)` — mesma convenção do relatório operacional.
- **RF4 — Sem duplicação por joins.** `pagamentos.consulta_id` é único; agregações com
  `SUM`/`COUNT` no banco sobre o join 1:1 com `consultas` (e N:1 com `unidades`/
  `profissionais`) não multiplicam valores. Nada é carregado em memória para somar.
- **RF5 — Centavos.** Todo valor monetário é inteiro em centavos no backend e no CSV;
  exibição em reais apenas na tela.
- **RF6 — Sem dados pessoais.** A resposta não contém nenhum dado de paciente
  (nem nome, nem id de paciente); apenas agregações.
- **RF7 — Unidade nunca vem do cliente como autorização.** Admin pode omitir `unidade_id`
  (todas as unidades) ou escolher uma ativa. Recepção precisa informar `unidade_id` (422
  sem ele) e o servidor confere o vínculo na tabela `recepcao_unidade`; unidade não
  vinculada → 403. `profissional_id`, quando informado, precisa ser de profissional ativo.
- **RF8 — Limitações dos dados históricos (documentadas na tela e na spec).**
  1. Só existem pagamentos para consultas `particular`; consultas por convênio não geram
     `pagamentos` (RN5: o convênio não cobra do paciente), então repasses de convênio não
     aparecem no painel (fora do MVP).
  2. Consultas anteriores à funcionalidade de pagamentos não têm registro financeiro.
  3. Cartão é aprovado na hora (`pago_em = criado_em`); Pix é simulado (código fictício).
  4. O painel reflete o estado atual dos pagamentos (snapshot), não um livro-razão
     histórico imutável.

## 4. Permissões

- Admin e recepção acessam (`exige_perfil("admin", "recepcao")`).
- Sem autenticação → 401; profissional e paciente → 403.
- Admin: todas as unidades (ou uma). Recepção: somente as unidades vinculadas.

## 5. Backend

### `GET /api/relatorios/financeiro`

Query: `data_inicio`, `data_fim` (obrigatórios), `unidade_id`, `profissional_id` (opcionais).

Resposta `FinanceiroOut`:

```json
{
  "indicadores": {
    "recebido_centavos": 0, "pendente_centavos": 0, "estornado_centavos": 0,
    "receita_liquida_centavos": 0,
    "pagos": 0, "pendentes": 0, "estornados": 0
  },
  "por_forma": [{"forma": "pix", "valor_centavos": 0}],
  "por_unidade": [{"unidade_id": 1, "nome": "Centro", "valor_centavos": 0}],
  "por_profissional": [{"profissional_id": 1, "nome": "Dr. João", "valor_centavos": 0}],
  "por_dia": [{"data": "2026-11-01", "recebido_centavos": 0, "estornado_centavos": 0}]
}
```

`por_dia` cobre o período inteiro (dias sem movimento entram zerados), no fuso da
aplicação, com o mesmo deslocamento fixo do relatório operacional.

## 6. Frontend

Aba "Financeiro" na página `/relatorios` (abas no padrão existente `.abas`, como na
agenda), preservando a aba "Operacional" atual:

- Filtros próprios: período (padrão: últimos 29 dias), unidade (admin: "Todas as
  unidades"; recepção: só as vinculadas) e profissional.
- Cards: total recebido, total pendente, total estornado, receita líquida e quantidades
  por status.
- Gráfico de evolução diária (barras em CSS, como o operacional) de recebido, com
  estornado no tooltip.
- Tabelas: distribuição por forma de pagamento, resumo por unidade e por profissional
  (valores em reais).
- Exportação CSV com os dados já filtrados (`gerarCsvFinanceiro`), no padrão do CSV
  operacional (BOM, `;`, aspas).
- Estados de carregamento (spinner), erro e vazio (nenhum pagamento no período).
- Sem novas dependências; design system atual.

## 7. Critérios de aceitação

1. Recebido soma os pagamentos com `pago_em` no período, mesmo que estornados depois
   (`status IN ('pago','estornado')`); pendentes entram apenas no indicador de pendente
   (com `criado_em` no período) e nunca na receita.
2. Pagamento pago e estornado no mesmo período resulta em receita líquida zero; pago em
   período anterior e estornado no atual registra a devolução no período atual; estorno de
   pagamento nunca pago (`pago_em` nulo) não gera saída de caixa.
3. Agrupamentos por forma, unidade e profissional somam exatamente os recebidos do
   período, sem duplicação, e com valores em centavos.
4. Pagamentos com datas fora do período ficam de fora de todos os indicadores.
5. Admin sem `unidade_id` recebe todas as unidades; recepção sem `unidade_id` recebe 422;
   recepção com unidade não vinculada recebe 403; paciente/profissional recebem 403 e
   sem autenticação, 401.
6. A resposta não expõe dados de pacientes.
7. A página `/relatorios` mantém os relatórios operacionais e ganha a aba "Financeiro"
   com cards, gráfico, tabelas, filtros, CSV, carregamento, erro e vazio.
8. A suíte completa (backend e frontend) e o build passam; migrações continuam aplicando
   (nenhuma migração nova é necessária).

Critérios 1–6: testes de backend. Critério 7: testes de frontend.
