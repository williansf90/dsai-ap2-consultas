# Tarefas — Gestão de Estoque, Compras e Insumos Clínicos

## 1. Spec
- [x] Escrever SPEC/2026-11-30-gestao-estoque-compras-insumos.md
- [x] Commit da SPEC (somente ela)

## 2. Backend — modelagem e migration
- [x] Migration Alembic baseada no head `d9e8f7a6b5c4`
- [x] `app/estoque/models.py` (todas as entidades)
- [x] `app/estoque/enums.py`
- [x] Registrar modelos em `app/modelos.py`
- [x] Teste de upgrade/downgrade da migration

## 3. Backend — schemas
- [x] `app/estoque/schemas.py`

## 4. Backend — service
- [x] `app/estoque/service.py`
- [x] `app/estoque/compras.py`
- [x] `app/estoque/transferencias.py`
- [x] `app/estoque/inventario.py`
- [x] `app/estoque/kits.py`
- [x] `app/estoque/relatorios.py`
- [x] Auditoria `estoque.*` na mesma transação

## 5. Backend — router e integração
- [x] `app/estoque/router.py`
- [x] Registrar router em `app/main.py`

## 6. Frontend
- [x] `src/features/estoque/` (tipos, service, componentes)
- [x] Rotas em `App.tsx`
- [x] Testes frontend (Vitest)

## 7. Testes backend
- [x] `tests/backend/test_estoque.py` (cobertura dos critérios de aceite)

## 8. Qualidade e commit
- [x] `npm test` completo (327 testes passando)
- [x] `npm run build` (TypeScript compila sem erros)
- [x] `git diff --check` (sem erros de whitespace)
- [x] Commit da implementação
