# Plano de Implementação — Gestão de Estoque, Compras e Insumos Clínicos

Baseado na SPEC `SPEC/2026-11-30-gestao-estoque-compras-insumos.md`.

## Módulo: `estoque`

### 1. Spec
- [ ] Escrever SPEC/2026-11-30-gestao-estoque-compras-insumos.md
- [ ] Commit da SPEC (somente ela)

### 2. Backend — modelagem e migration
- [ ] Migration Alembic baseada no head `d9e8f7a6b5c4` (tabelas de estoque)
- [ ] `app/estoque/models.py` (todas as entidades)
- [ ] `app/estoque/enums.py` (tipos de movimentação, status)
- [ ] Registrar modelos em `app/modelos.py`
- [ ] Teste de upgrade/downgrade da migration

### 3. Backend — schemas
- [ ] `app/estoque/schemas.py` (categorias, produtos, fornecedores, lotes, saldos, movimentações, requisições, pedidos, recebimentos, transferências, inventário, kits, consumo, relatórios)

### 4. Backend — service
- [ ] `app/estoque/service.py` (catalogo, saldo, movimentações com FOR UPDATE, FEFO)
- [ ] `app/estoque/compras.py` (requisições, aprovações, pedidos, recebimento)
- [ ] `app/estoque/transferencias.py` (solicitação, aprovação, separação, trânsito, recebimento)
- [ ] `app/estoque/inventario.py` (abrir, contagem, aprovação, ajuste, fechar)
- [ ] `app/estoque/kits.py` (kits, reserva, consumo, devolução)
- [ ] `app/estoque/relatorios.py` (indicadores, exportação)
- [ ] Auditoria `estoque.*` na mesma transação

### 5. Backend — router e integração
- [ ] `app/estoque/router.py` (todos os endpoints)
- [ ] Registrar router em `app/main.py`

### 6. Frontend
- [ ] `src/features/estoque/` (tipos, service, componentes: catalogo, fornecedores, saldo, lotes, movimentacoes, compras, requisicoes, transferencias, inventario, kits, consumo, relatorios)
- [ ] Rotas em `App.tsx` (admin/recepcao/profissional)
- [ ] Testes frontend (Vitest)

### 7. Testes backend
- [ ] `tests/backend/test_estoque.py` (CRUD, saldo, lotes, FEFO, entradas/saídas, compras, transferências, inventário, kits, consumo, auditoria, autorização, isolamento, concorrência, idempotência, relatórios)

### 8. Qualidade e commit
- [ ] `pytest` (suíte completa backend)
- [ ] `npm test` (frontend)
- [ ] `npm run build` (frontend)
- [ ] `git diff --check`
- [ ] Commit da implementação (feat(estoque): ...)

## Decisões de MVP

- Saldo nunca negativo: `FOR UPDATE` em saldos/lotes dentro de transação PostgreSQL.
- Idempotência: `chave_idempotencia` única nas movimentações de recebimento/transferência.
- Custo médio calculado a partir de movimentações de entrada nos relatórios.
- Isolamento por unidade: unidade válida = vinculada ao usuário (exceto admin); nunca confiar no frontend.
- Nenhum medicamento/substância controlada no MVP.
- Dois commits separados (spec e implementação), nenhum push.
