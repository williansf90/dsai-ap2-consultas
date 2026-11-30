# Plano de Implementação — Faturamento de Convênios, TISS, Glosas e Recursos

Baseado na SPEC `SPEC/2026-11-30-faturamento-convenios-tiss-glosas-recursos.md`.

## Módulo: `faturamento`

### 1. Spec
- [x] Escrever SPEC/2026-11-30-faturamento-convenios-tiss-glosas-recursos.md
- [x] Commit da SPEC (somente ela)

### 2. Backend — modelagem e migration
- [x] Migration Alembic baseada no head (tabelas de faturamento)
- [x] `app/faturamento/models.py` (todas as entidades)
- [x] `app/faturamento/enums.py` (tipos de guia, status, glosa, recurso)
- [x] `app/faturamento/constants.py` (códigos e limites de domínio)
- [x] Registrar modelos em `app/modelos.py`
- [x] Teste de upgrade/downgrade da migration

### 3. Backend — schemas
- [x] `app/faturamento/schemas.py` (tabelas, catálogo TUSS, autorizações, guias, lotes, glosas, recursos, conciliação, relatórios)

### 4. Backend — service
- [x] `app/faturamento/service.py` (tabelas de honorários, catálogo TUSS)
- [x] `app/faturamento/autorizacoes/service.py` (solicitação, resposta, cancelamento, expiração)
- [x] `app/faturamento/guias/service.py` (geração, validação, edição, cancelamento, reprocessamento)
- [x] `app/faturamento/lotes/service.py` (criação, inclusão, fechamento, reabertura)
- [x] `app/faturamento/glosas/service.py` (registro, classificação, prazo)
- [x] `app/faturamento/recursos/service.py` (criação, fundamentação, decisão)
- [x] `app/faturamento/conciliacao/service.py` (recebimentos, conciliação, divergências)
- [x] `app/faturamento/relatorios/service.py` (indicadores, exportação)
- [x] Auditoria `faturamento.*` na mesma transação

### 5. Backend — router e integração
- [x] `app/faturamento/router.py` (todos os endpoints)
- [x] `app/faturamento/permissions.py` (resolução de permissão no backend)
- [x] Registrar router em `app/main.py`

### 6. Frontend
- [x] `src/features/faturamento/` (tipos, service, hooks, componentes)
- [x] Rotas em `App.tsx`
- [x] Testes frontend (Vitest)

### 7. Testes backend
- [x] `tests/backend/test_faturamento.py` e arquivos separados por domínio
- [x] Tabelas e TUSS, autorizações, guias, lotes, XML, retornos, glosas, recursos, financeiro, permissões, migrações

### 8. Qualidade e commit
- [x] `pytest` (suíte completa backend)
- [x] `npm test` (frontend)
- [x] `npm run build` (frontend)
- [x] `git diff --check`
- [ ] Commit da implementação (feat(faturamento): ...)
- [ ] Dois commits separados (spec e implementação), nenhum push

## Decisões de MVP

- Dinheiro em centavos (inteiros) no banco e na API.
- Datas em UTC no banco, exibidas em America/Sao_Paulo.
- Textos da interface e mensagens de erro em português.
- Permissões: admin, recepcao, profissional.
- Motor TISS: suporte a versões de layout, geração/leitura/validação de XML.
- Dois commits separados (spec e implementação), nenhum push.
