# Spec: Gestão de Estoque, Compras e Insumos Clínicos

**Arquivo:** `SPEC/2026-11-30-gestao-estoque-compras-insumos.md`
**Status:** em elaboração
**Módulo:** `app/estoque` (backend) e `src/features/estoque` (frontend)

---

## 1. Contexto

O MarcaConsulta já gerencia clínicas, unidades, pacientes, profissionais, agendamentos, atendimentos, convênios, pagamentos, caixa, repasses, relatórios financeiros, auditoria, notificações, documentos e termos de consentimento. Não existe ainda qualquer funcionalidade de controle de estoque de materiais clínicos.

Este módulo fecha o ciclo operacional da clínica: controlar os insumos consumidos nos atendimentos, desde a compra até o consumo clínico, com rastreabilidade por lote, validade, unidade e local de armazenamento.

## 2. Objetivos

Entregar um módulo real de estoque e compras, integrado à arquitetura existente, que permita:

- Cadastrar produtos/insumos com categorias, unidades de medida, estoque mínimo/máximo e ponto de reposição.
- Cadastrar fornecedores e associar produtos.
- Controlar estoque independente por unidade, com locais de armazenamento e saldos por produto/lote.
- Registrar movimentos de estoque imutáveis (entrada, saída, ajuste, reserva, transferência).
- Gerenciar lotes e validade com regra FEFO (First Expire, First Out) e bloqueio de vencidos.
- Fluxo de compras: requisição → aprovação → pedido → recebimento (integral ou parcial).
- Transferências entre unidades com trânsito e recebimento.
- Inventário físico com contagem, divergência e ajuste auditável.
- Kits de consumo clínico associados a procedimentos/tipos de consulta, com reserva e consumo confirmado.
- Relatórios e dashboard de estoque com indicadores e exportação CSV.
- Auditoria completa de eventos de estoque e isolamento por unidade.

## 3. Escopo e Fora do Escopo

### Em escopo

Catálogo de produtos, categorias, fornecedores, estoque por unidade/local, lotes e validade (FEFO), movimentações, compras (requisições, aprovações, pedidos, recebimento), transferências entre unidades, inventário físico, kits e consumo clínico, relatórios/dashboard, auditoria, permissões por perfil e unidade, migrations Alembic, testes backend e frontend.

### Fora do escopo

- Cadastro de medicamentos ou substâncias controladas (MVP não contempla).
- Compra/venda de produtos ao paciente (varejo/farmácia).
- Integração com NF-e / documento fiscal real (apenas referência de documento).
- Compra centralizada com estoque de almoxarifado externo (apenas unidades da clínica).

## 4. Glossário

- **Produto:** item cadastrado no catálogo (insumo clínico ou material).
- **Categoria:** classificação hierárquica do produto.
- **Unidade:** clínica/unidade de atendimento (isolamento de estoque).
- **Local de armazenamento:** prateleira/geladeira/setor dentro de uma unidade.
- **Lote:** identificador de fabricação com validade; rastreável.
- **Movimentação:** registro imutável de entrada/saída/ajuste de estoque.
- **Saldo disponível:** quantidade fisicamente presente e não reservada.
- **Saldo reservado:** quantidade separada para consumo/transferência.
- **Saldo em trânsito:** quantidade transferida entre unidades ainda não recebida.
- **FEFO:** First Expire, First Out — consumir primeiro o lote que vence primeiro.
- **Kit:** lista de materiais necessários para um procedimento/tipo de consulta.
- **Consumo clínico:** baixa de estoque confirmada por um atendimento.

## 5. Regras de Negócio

1. **Isolamento por unidade:** todo estoque pertence a uma unidade. Nunca confiar na unidade enviada pelo frontend; validar no backend com base no usuário autenticado e permissões.
2. **Saldo nunca negativo:** usar bloqueio de linha (`FOR UPDATE`) e transação no PostgreSQL; impedir saldo negativo por concorrência.
3. **Movimentações imutáveis:** confirmação gera registro imutável; correções geram movimentos compensatórios.
4. **Idempotência:** repetir confirmação de recebimento/transferência não duplica lançamentos (chave de idempotência).
5. **FEFO:** saídas (consumo) priorizam lotes com validade mais próxima, entre lotes ativos e não vencidos.
6. **Não consumir vencido/bloqueado:** lotes vencidos, em quarentena ou bloqueados não podem ser consumidos.
7. **Produto com movimentação histórica não é excluído:** somente desativado.
8. **Duplicidade:** impedir código interno/código de barras duplicado para produtos ativos.
9. **Transferência:** produto só fica disponível na unidade destino após o recebimento confirmado.
10. **Inventário:** ajustes aprovados geram movimentações auditáveis; contagem não sobrescreve silenciosamente movimentações concorrentes.
11. **Consumo clínico:** somente baixa efetivamente confirmada; não baixa automática por agendamento.
12. **Auditoria:** eventos `estoque.*` registrados na mesma transação da operação.
13. **Dinheiro:** valores em centavos (inteiro); datas em UTC no banco, exibição em `America/Sao_Paulo`.
14. **Textos em português.**

## 6. Fluxos Operacionais

1. **Compra:** unidade cria requisição → aprovada → pedido de compra (fornecedor, preços, totais) → enviado → recebimento (integral/parcial) gera entrada de estoque e lotes.
2. **Transferência:** solicitação origem → aprovação → separação → baixa origem + trânsito → recebimento destino → disponível no destino.
3. **Consumo clínico:** kit sugerido → reserva → confirma consumo (baixa) → devolução de não usados.
4. **Inventário:** abrir → contagem física → divergências → aprovação → ajustes → fechar.
5. **Ajuste de saldo:** movimento compensatório com auditoria.

## 7. Perfis e Permissões

Perfis existentes (não criar novos): `admin`, `recepcionista`/`recepcao`, `profissional`, `paciente`.

| Ação | admin | recepcao | profissional | paciente |
|---|---|---|---|---|
| Consultar estoque/saldos | sim | sim (vinculadas) | sim (vinculadas) | não |
| Cadastrar/editar produtos | sim | não | não | não |
| Gerenciar fornecedores | sim | não | não | não |
| Criar requisições | sim | sim | sim | não |
| Aprovar requisições | sim | sim | não | não |
| Criar pedidos de compra | sim | sim | não | não |
| Receber compras | sim | sim | não | não |
| Transferir produtos | sim | sim | não | não |
| Ajustar estoque | sim | sim | não | não |
| Realizar inventário | sim | sim | não | não |
| Confirmar consumo clínico | sim | sim | sim | não |
| Consultar custos e relatórios | sim | sim | não | não |

Isolamento por unidade: admin vê todas; recepcao/profissional veem apenas unidades vinculadas ao usuário. Paciente não acessa o módulo administrativo de estoque.

## 8. Entidades

### estoque_categorias
id (PK), nome, nome_busca, categoria_pai_id (FK autocategoria, nullable), ativo, criado_em

### estoque_produtos
id (PK), codigo_interno (unique), codigo_barras (unique, nullable), nome, descricao, categoria_id (FK), fabricante, marca, unidade_medida, unidade_compra, fator_conversao, ativo, estoque_minimo, estoque_maximo, ponto_reposicao, controle_lote (bool), controle_validade (bool), armazenamento_especial (bool), observacoes, criado_em, criado_por_id (FK usuarios)

### estoque_locais_armazenamento
id (PK), unidade_id (FK unidades), nome, descricao, ativo

### estoque_saldo_produto (saldo por produto/unidade)
id (PK), produto_id (FK), unidade_id (FK), saldo_disponivel (int), saldo_reservado (int), saldo_em_transito (int), atualizado_em
Unique(produto_id, unidade_id)

### estoque_saldo_lote (saldo por lote/unidade/local)
id (PK), lote_id (FK), unidade_id (FK), local_id (FK nullable), quantidade (int)
Unique(lote_id, unidade_id, local_id)

### estoque_lotes
id (PK), produto_id (FK), fornecedor_id (FK nullable), numero_lote, data_fabricacao (date nullable), data_validade (date nullable), quantidade_recebida, quantidade_atual, unidade_id (FK), local_id (FK nullable), documento_origem, responsavel_recebimento_id (FK usuarios nullable), status (ativo/vencido/bloqueado/quarentena), criado_em

### estoque_movimentacoes
id (PK), produto_id (FK), lote_id (FK nullable), unidade_id (FK), local_id (FK nullable), tipo (entrada_compra, entrada_devolucao, saida_consumo, saida_perda, ajuste_positivo, ajuste_negativo, transferencia_saida, transferencia_entrada, reserva, liberacao_reserva, devolucao_fornecedor, bloqueio, desbloqueio), quantidade (int, sinal conforme tipo), custo_unitario_centavos (int nullable), custo_total_centavos (int nullable), documento_referencia, motivo, observacoes, operacao_origem (texto), chave_idempotencia (unique nullable), usuario_id (FK usuarios), criado_em (UTC)

### estoque_fornecedores
id (PK), razao_social, nome_fantasia, cnpj (unique nullable), inscricao_estadual (nullable), contato, telefone, email, endereco, situacao_cadastral, observacoes, prazo_medio_entrega_dias, condicoes_comerciais, ativo, criado_em

### estoque_produto_fornecedor (associação)
id (PK), produto_id (FK), fornecedor_id (FK), preco_ultima_compra_centavos (int), atualizado_em
Unique(produto_id, fornecedor_id)

### estoque_requisicoes
id (PK), unidade_id (FK), responsavel_id (FK usuarios), justificativa, prioridade (baixa/media/alta), status (rascunho, enviado, aprovacao, aprovada, rejeitada, convertida_pedido, cancelada), criado_em, atualizado_em

### estoque_requisicao_itens
id (PK), requisicao_id (FK), produto_id (FK), quantidade, observacoes

### estoque_pedidos_compra
id (PK), fornecedor_id (FK), unidade_destino_id (FK), responsavel_id (FK usuarios), desconto_centavos, frete_centavos, condicoes_pagamento, prazo_previsto (date), status (rascunho, aprovado, enviado, parcialmente_recebido, recebido, cancelado), subtotal_centavos, total_centavos, criado_em, atualizado_em

### estoque_pedido_itens
id (PK), pedido_id (FK), produto_id (FK), quantidade_pedida, quantidade_recebida, preco_unitario_centavos, desconto_centavos

### estoque_recebimentos
id (PK), pedido_id (FK), responsavel_id (FK usuarios), documento_fiscal_referencia, observacoes, criado_em

### estoque_recebimento_itens
id (PK), recebimento_id (FK), pedido_item_id (FK), quantidade_recebida, lote_id (FK nullable), numero_lote, data_validade, custo_unitario_centavos, status (aceito/rejeitado)

### estoque_transferencias
id (PK), unidade_origem_id (FK), unidade_destino_id (FK), solicitante_id (FK usuarios), aprovador_id (FK nullable), status (solicitada, aprovada, separada, em_transito, recebida, cancelada, divergencia), criado_em, atualizado_em

### estoque_transferencia_itens
id (PK), transferencia_id (FK), produto_id (FK), lote_id (FK nullable), numero_lote, data_validade, quantidade, quantidade_confirmada (nullable)

### estoque_inventarios
id (PK), unidade_id (FK), responsavel_id (FK usuarios), status (aberto, aprovado, fechado), data_inicio, data_fechamento (nullable), observacoes

### estoque_inventario_itens
id (PK), inventario_id (FK), produto_id (FK), lote_id (FK nullable), quantidade_contada, quantidade_sistema, divergencia, aprovado (bool)

### estoque_kits
id (PK), nome, descricao, tipo_consulta_id (FK nullable), procedimento (texto), unidade_id (FK), ativo, criado_em

### estoque_kit_itens
id (PK), kit_id (FK), produto_id (FK), quantidade, unidade_medida

### estoque_alertas (visão/registro de alertas gerados)
id (PK), tipo (validade_proxima, lote_vencido, estoque_baixo, sem_movimentacao, lote_quarentena), produto_id (FK nullable), lote_id (FK nullable), unidade_id (FK), resolvido (bool), criado_em

## 9. Relacionamentos

- Categoria → produtos (1:N), categoria_pai → subcategorias (1:N autocategoria)
- Produto → lotes (1:N), movimentações (1:N), saldos (1:N), kit_itens (1:N), produto_fornecedor (1:N)
- Unidade → saldos, lotes, locais, movimentações, transferências (origem/destino), inventários, requisições, pedidos
- Local de armazenamento → saldos de lote
- Lote → saldos de lote, movimentações, recebimento_itens
- Fornecedor → pedidos, produto_fornecedor
- Pedido → pedido_itens, recebimentos
- Pedido_item → recebimento_itens
- Recebimento → recebimento_itens, movimentações de entrada
- Transferência → transferencia_itens, movimentações (saída origem/entrada destino)
- Kit → kit_itens
- Usuário → responsável por requisições, pedidos, recebimentos, transferências, inventários, movimentações

## 10. Estados e Transições

**Requisição:** rascunho → enviado → em_aprovação → aprovada/rejeitada → convertida_pedido / cancelada
**Pedido de compra:** rascunho → aprovado → enviado → parcialmente_recebido → recebido / cancelado
**Transferência:** solicitada → aprovada → separada → em_transito → recebida / cancelada / divergencia
**Inventário:** aberto → aprovado → fechado
**Lote:** ativo → vencido / bloqueado / quarentena

## 11. APIs (Backend)

Prefixo `/api/estoque`. Todos com autenticação e autorização no backend.

### Catálogo
- `GET /estoque/categorias` — lista paginada
- `POST /estoque/categorias` — criar (admin)
- `PATCH /estoque/categorias/{id}` — editar (admin)
- `GET /estoque/produtos` — lista paginada com filtros
- `POST /estoque/produtos` — criar (admin)
- `PATCH /estoque/produtos/{id}` — editar (admin)
- `POST /estoque/produtos/{id}/desativar` — desativar (admin)
- `GET /estoque/produtos/{id}/movimentacoes` — histórico do produto

### Fornecedores
- `GET /estoque/fornecedores` — lista paginada
- `POST /estoque/fornecedores` — criar (admin)
- `PATCH /estoque/fornecedores/{id}` — editar (admin)
- `GET /estoque/fornecedores/{id}/produtos` — produtos associados
- `GET /estoque/fornecedores/{id}/historico-precos` — histórico de preços

### Estoque / Saldo
- `GET /estoque/saldos` — saldo por unidade/produto (filtros)
- `GET /estoque/saldos/{unidade_id}` — saldo da unidade
- `GET /estoque/alertas` — alertas (estoque baixo, vencidos, etc.)

### Lotes
- `GET /estoque/lotes` — lista paginada
- `GET /estoque/lotes/{id}` — detalhe com rastreabilidade
- `POST /estoque/lotes/{id}/bloquear` — bloquear
- `POST /estoque/lotes/{id}/desbloquear` — desbloquear
- `POST /estoque/lotes/{id}/quarentena` — colocar em quarentena
- `POST /estoque/lotes/{id}/perda` — registrar perda
- `GET /estoque/lotes/{id}/rastreabilidade` — onde foi usado / unidades que receberam

### Movimentações
- `GET /estoque/movimentacoes` — livro paginado com filtros
- `POST /estoque/movimentacoes/ajuste` — ajuste de saldo (admin/recepcao)

### Requisições
- `GET /estoque/requisicoes` — lista
- `POST /estoque/requisicoes` — criar
- `POST /estoque/requisicoes/{id}/aprovar` — aprovar
- `POST /estoque/requisicoes/{id}/rejeitar` — rejeitar

### Pedidos de compra
- `GET /estoque/pedidos-compra` — lista
- `POST /estoque/pedidos-compra` — criar
- `PATCH /estoque/pedidos-compra/{id}` — editar (se não recebido)
- `POST /estoque/pedidos-compra/{id}/enviar` — enviar
- `POST /estoque/pedidos-compra/{id}/receber` — recebimento (integral/parcial)

### Transferências
- `GET /estoque/transferencias` — lista
- `POST /estoque/transferencias` — solicitar
- `POST /estoque/transferencias/{id}/aprovar` — aprovar
- `POST /estoque/transferencias/{id}/separar` — separar (baixa origem)
- `POST /estoque/transferencias/{id}/receber` — receber destino

### Inventário
- `GET /estoque/inventarios` — lista
- `POST /estoque/inventarios` — abrir
- `POST /estoque/inventarios/{id}/contar` — registrar contagem
- `POST /estoque/inventarios/{id}/aprovar` — aprovar (gera ajustes)
- `POST /estoque/inventarios/{id}/fechar` — fechar

### Kits / Consumo
- `GET /estoque/kits` — lista
- `POST /estoque/kits` — criar
- `POST /estoque/kits/{id}/reservar` — reservar materiais
- `POST /estoque/consumo/confirmar` — confirmar consumo (baixa)
- `POST /estoque/consumo/devolver` — devolver itens não usados

### Relatórios
- `GET /estoque/relatorios/indicadores` — dashboard (valor, abaixo mínimo, vencidos, compras, consumo, perdas, etc.)
- `GET /estoque/relatorios/exportar` — CSV

### Auditoria
Eventos internos: `estoque.produto.criar`, `estoque.produto.editar`, `estoque.fornecedor.criar`, `estoque.compra.criar`, `estoque.compra.aprovar`, `estoque.compra.receber`, `estoque.movimentacao.criar`, `estoque.transferencia.criar`, `estoque.transferencia.receber`, `estoque.inventario.abrir`, `estoque.inventario.fechar`, `estoque.ajuste.criar`, `estoque.consumo.confirmar`, `estoque.lote.bloquear`.

## 12. Movimentações

Tipos: `entrada_compra`, `entrada_devolucao`, `saida_consumo`, `saida_perda`, `ajuste_positivo`, `ajuste_negativo`, `transferencia_saida`, `transferencia_entrada`, `reserva`, `liberacao_reserva`, `devolucao_fornecedor`, `bloqueio`, `desbloqueio`.

Cada movimentação registra: produto, lote (quando aplicável), unidade, local, tipo, quantidade, custo unitário, custo total, data/hora (UTC), usuário, documento relacionado, motivo, observações, referência à operação de origem, chave de idempotência.

## 13. Compras

Requisição (campos: unidade, responsável, produtos, quantidades, justificativa, prioridade, data, situação). Aprovação conforme permissões. Pedido de compra com fornecedor, produtos, quantidades, preços, descontos, frete, condições de pagamento, prazo, unidade destino; totais calculados no backend. Recebimento integral/parcial com lotes, validades, custos efetivos, documento fiscal; gera entrada e atualiza saldos na mesma transação; idempotência impede duplicação.

## 14. Fornecedores

CRUD, associação produto-fornecedor, histórico de preços de aquisição, histórico de entregas, avaliação operacional, consulta de pedidos e notas/documentos.

## 15. Lotes e Validade

Número do lote, produto, fabricante, data fabricação, data validade, qtd recebida, saldo atual, unidade, localização, documento origem, fornecedor, responsável. FEFO no consumo. Alertas de validade próxima, vencidos, estoque baixo, sem movimentação, quarentena.

## 16. Transferências entre Unidades

Solicitação → aprovação → separação → baixa origem → trânsito → recebimento destino → confirmação quantidades → divergências. Preservar lote/validade. Não disponível no destino antes do recebimento. Cancelamento conforme estado, sem comprometer saldo.

## 17. Inventário

Abrir por unidade, selecionar categorias/produtos, responsável, contagem física (cega opcional), segunda contagem, divergências, aprovação, ajuste, fechamento. Ajustes auditáveis. Tratar movimentações durante inventário aberto; não sobrescrever silenciosamente concorrentes.

## 18. Kits e Consumo Clínico

Kits configuráveis (produto, quantidade, unidade, procedimento/tipo consulta, unidade aplicável, ativo). Sugerir materiais antes do procedimento. Reservar, confirmar consumo real, ajustar quantidades, devolver não usados, registrar perdas. Custo de materiais por atendimento. Integrar ao PEP sem dados clínicos desnecessários. Somente consumo confirmado baixa saldo. Não baixa automática por agendamento.

## 19. Relatórios e Dashboard

Indicadores: valor total em estoque, produtos ativos, abaixo do mínimo, próximos vencimento, vencidos, compras no período, consumo no período, perdas, transferências pendentes, requisições aguardando aprovação, pedidos parcialmente recebidos, custo médio por produto, consumo por unidade/profissional/procedimento, evolução mensal compras e consumo. Filtros: período, unidade, categoria, produto, fornecedor, responsável. Backend calcula com consultas eficientes (sem carregar tudo em memória). Paginação e exportação CSV.

## 20. Segurança

Perfis existentes; nenhuma nova permissão sem justificativa. Isolamento por unidade; validar unidade no backend. Paciente sem acesso ao módulo administrativo. Proteger dados de fornecedores e valores comerciais.

## 21. Auditoria e Concorrência

Eventos `estoque.*` na mesma transação que movimentação/saldo. Testar concorrência no mesmo produto/lote. Constraints e índices protegendo integridade. Bloqueio de linhas (`FOR UPDATE`) para impedir saldo negativo.

## 22. Migrations

Migration Alembic única baseada no head `d9e8f7a6b5c4`. Criar todas as tabelas acima, chaves estrangeiras, índices, constraints (saldo não negativo via aplicação + check onde aplicável), downgrade seguro, teste upgrade/downgrade em PostgreSQL real (pgserver nos testes).

## 23. Testes

Backend: CRUD produtos, categorias, fornecedores, associação, saldo por unidade, lotes, validade, FEFO, entradas, saídas, ajustes, reservas, transferências, recebimentos, requisições, aprovações, pedidos, recebimento parcial, inventário, divergências, kits, consumo, devolução, rastreabilidade, prevenção saldo negativo, idempotência, concorrência, autorização, isolamento por unidade, auditoria, relatórios, migrations.

Frontend: cadastro/edição produtos, fornecedores, listagem/filtros, saldo, lotes, alertas validade, movimentações, requisição, aprovação, pedido, recebimento parcial, transferências, inventário, kits, consumo, relatórios, permissões, loading, vazio, erros.

## 24. Critérios de Aceite

1. SPEC commitada antes de qualquer código.
2. Backend: todos os endpoints funcionam com autenticação/autorização e isolamento por unidade.
3. Saldo nunca negativo, mesmo em concorrência.
4. FEFO respeitado no consumo.
5. Recebimento gera entrada e atualiza saldo na mesma transação (idempotente).
6. Transferência só disponível no destino após recebimento.
7. Ajustes de inventário geram movimentações auditáveis.
8. Consumo clínico só baixa saldo quando confirmado.
9. Eventos de auditoria `estoque.*` registrados.
10. Migration aplica e faz downgrade corretamente.
11. Testes backend e frontend passam; `npm run build` ok; `git diff --check` ok.
12. Dois commits separados (spec e implementação), nenhum push.

## 25. Riscos e Decisões Técnicas

- Concorrência: usar `SELECT ... FOR UPDATE` em saldos/lotes dentro de transação.
- Idempotência: chave única em `chave_idempotencia` nas movimentações de recebimento/transferência.
- Custo médio: calcular no relatório a partir de movimentações de entrada (não armazenar preço flutuante no produto).
- Isolamento: unidade válida = unidade vinculada ao usuário (exceto admin), nunca aceitar do frontend.
- Não duplicar entidades existentes (usuário, unidade, tipo_consulta); reutilizar via FK.

---

Esta spec entra em commit ANTES do código, conforme AGENTS.md.
