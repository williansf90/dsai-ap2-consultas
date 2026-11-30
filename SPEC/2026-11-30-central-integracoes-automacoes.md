# Central de Integrações e Automações

**Versão:** 1.0  
**Data:** 2026-11-30  
**Módulo:** `integracoes`  
**Arquivo:** `SPEC/2026-11-30-central-integracoes-automacoes.md`

---

## 1. Contexto e justificativa

O MarcaConsulta é um sistema de gestão de clínicas e consultórios que já possui módulos consolidados (agendamento, atendimento, prontuário, financeiro, estoque, auditoria, etc.). Cada módulo opera de forma coesa internamente, mas o sistema não possui mecanismo nativo para:

- expor dados e operações a sistemas externos de forma controlada e versionada;
- receber eventos de negócio de outros sistemas;
- emitir eventos de negócio próprios para consumo externo;
- executar automações reativas a eventos internos;
- acompanhar a execução dessas integrações (entregas, falhas, retentativas).

A Central de Integrações e Automações preenche essa lacuna, transformando o MarcaConsulta em uma plataforma capaz de se comunicar com sistemas externos, disponibilizar uma API pública controlada, emitir eventos de negócio, receber e processar automações e permitir que administradores acompanhem a execução dessas integrações.

A especificação é específica para o código encontrado no repositório: reusa a pilha existente (FastAPI, SQLAlchemy, Pydantic, PostgreSQL, Alembic), os padrões de modelo/serviço/roteador, autenticação JWT, permissões por perfil, trilha de auditoria (`RegistroAuditoria`), paginação (`paginar`) e relógio controlável (`Relogio`).

---

## 2. Problema que a funcionalidade resolve

Hoje, uma clínica que precise integrar o MarcaConsulta a um sistema externo (ex.: prontuário de outro fornecedor, faturamento, portal do paciente externo) não tem:

- um catálogo de eventos de negócio emitidos pelo sistema;
- uma forma confiável de entregar esses eventos (outbox com retentativas);
- credenciais de API revogáveis e com escopos granulares;
- webhooks assinados e protegidos contra SSRF e replay;
- automações configuráveis via interface;
- um painel de observabilidade das integrações.

Sem isso, integrações são frágeis, eventos se perdem em falhas de rede, não há trilha de quem consumiu o que, e automações exigem código sob medida.

---

## 3. Objetivos e resultados esperados

- Oferecer uma API externa versionada (`/api/v1/integracoes/...`) reutilizando regras de negócio existentes, sem contornar validações da interface.
- Emitir eventos de negócio reais nos pontos corretos do fluxo (após confirmação de transação).
- Garantir entrega confiável via Transactional Outbox com `FOR UPDATE SKIP LOCKED`, retentativas com backoff exponencial e idempotência.
- Gerenciar tokens de API com hash SHA-256, exposição do segredo uma única vez, escopos granulares, expiração e revogação.
- Entregar webhooks com assinatura HMAC-SHA256, validação de timestamp (anti-replay) e proteção contra SSRF.
- Permitir automações configuráveis (gatilho, condições, ações) sem execução de código arbitrário.
- Fornecer painel administrativo com métricas reais do banco.
- Integrar ao mecanismo de auditoria existente.
- Garantir isolamento por clínica e não expor dados clínicos sensíveis em endpoints genéricos.

---

## 4. Escopo funcional

### 4.1 Dentro do escopo

1. **Painel geral de integrações** — indicadores reais (quantidade de integrações, ativas/inativas, webhooks, eventos processados/pendentes, entregas bem-sucedidas/falhadas, automações ativas, execuções, tarefas pendentes/em processamento/falhadas, últimas atividades, erros recentes). Filtros por período, integração, tipo de evento, situação e clínica (respeitando permissões).

2. **Catálogo de eventos de negócio** — registro de eventos com identificador único, nome, versão do contrato, data/hora, clínica, entidade de origem, tipo da entidade, correlação, causalidade, chave de idempotência, dados e metadados. Catálogo documentado.

3. **Transactional Outbox** — registro pendente, busca de não processados, reserva com `FOR UPDATE SKIP LOCKED`, impedimento de processamento concorrente, tentativas, erros, sucesso, recuperação de processamentos interrompidos, idempotência, monitoramento.

4. **API externa versionada** — `/api/v1/integracoes/` com consulta de agendamentos, disponibilidade, pacientes (protegida), profissionais, clínicas, eventos, pagamentos, situação de operações, criação e cancelamento de agendamentos. Paginação, filtros, ordenação controlada, respostas e erros padronizados, OpenAPI, limites de requisição, logs, auditoria.

5. **Gestão de tokens de API** — criação, nome, finalidade, escopos, validade, data de criação, último uso, revogação, situação, auditoria de utilização. Tokens com entropia criptográfica, segredo exibido somente na criação, somente hash armazenado, nunca exibido depois, revogação imediata, expiração, escopos granulares, associação à clínica, último uso sem segredo, nunca em logs.

6. **Gestão de webhooks** — cadastro, edição, ativação, desativação, remoção, teste de conexão, histórico, payload, resposta, reenvio, pausa/retomada. Assinatura HMAC-SHA256 com cabeçalhos (id do evento, timestamp, assinatura, versão). Segredo criptografado com chave externa ao banco. Proteção contra SSRF (HTTPS em produção, bloqueio de localhost/loopback/privados/link-local/metadados de nuvem, controle de redirecionamentos, timeout, limite de resposta). Retentativas com backoff exponencial e jitter. Situações: pendente, em processamento, entregue, falhou, aguardando nova tentativa, suspenso, cancelado.

7. **Central de automações** — criação, nome, descrição, evento disparador, condições, ações, ativa/desativa, execuções, erros, reprocessamento, teste sem efeitos reais. Gatilhos a partir de eventos reais. Condições validadas (sem eval/exec/SQL arbitrário/JS do usuário). Ações somente para operações existentes (notificação, webhook, tarefa interna, alerta operacional). Proteção contra ciclos de automação.

8. **Agendamento de tarefas e workers** — worker executável independentemente da API, inicialização controlada, configuração por ambiente, encerramento gracioso, tratamento de exceções, recuperação de tarefas interrompidas, prevenção de execução simultânea, logs estruturados, limites de concorrência, monitoramento.

9. **Adaptadores** — contratos para autenticação externa, transporte, envio de mensagens, consumo de eventos, sincronização, tratamento de erros, conversão de dados. Implementação real de webhook genérico quando não houver provedor externo.

10. **Segurança, privacidade e conformidade** — isolamento por clínica, autorização por perfil/permissão, verificação de escopos, expiração/revogação de tokens, armazenamento seguro de segredos, criptografia de credenciais, proteção SSRF, proteção contra replay, idempotência, limitação de requisições, prevenção de vazamento em logs, auditoria, validação de entradas, proteção contra acesso horizontal/vertical, LGPD, minimização de dados, retenção de histórico.

11. **Auditoria** — criação/revogação de tokens, alteração de escopos, criação/alteração de webhooks, ativação/desativação, alteração de segredos, criação/alteração de automações, execuções manuais, reprocessamentos, alterações administrativas, falhas de segurança. Identifica usuário, clínica, operação, horário, resultado.

12. **Modelagem de banco de dados** — tabelas para integrações, credenciais, tokens, escopos, webhooks, assinaturas de eventos, eventos de saída, entregas, tentativas, automações, condições, ações, execuções, tarefas, registros de processamento, configurações. Migrations Alembic completas com downgrade.

13. **Backend** — módulo `app/integracoes/` com models, schemas, routers, services, outbox, webhooks, api_tokens, automations, workers, adapters, tasks, exceptions, tests.

14. **Frontend** — `src/features/integracoes/` com dashboard, eventos, tokens, webhooks, automações, monitoramento. Rotas, serviço de API, componentes.

15. **Testes** — backend (pytest) e frontend (Vitest) para todos os critérios de aceite.

16. **Documentação** — autenticação da API, criação/uso de tokens, escopos, endpoints, paginação, erros, catálogo de eventos, estrutura de payloads, assinatura de webhooks, validação HMAC, retentativas, idempotência, configuração de automações, execução do worker, variáveis de ambiente, execução local, operação em produção.

### 4.2 Fora do escopo

- Integrações simuladas com provedores externos não configurados (não há credenciais nem documentação disponíveis).
- Sincronização bidirecional automática com prontuários externos.
- Exposição de prontuários, anamneses, exames ou documentos médicos em endpoints genéricos (dados de saúde exigem escopo explícito futuro).
- Execução de código arbitrário fornecido pelo usuário (eval/exec/JS/SQL).
- Alteração silenciosa de agendamentos, cancelamento de consultas, alteração de pagamentos ou modificação de dados clínicos por automações.
- Deploy ou alteração da infraestrutura de produção (Render) sem necessidade.
- Novas dependências externas obrigatórias além das já presentes no repositório (httpx já existe; cryptography não está instalada e não será adicionada — usa-se stdlib `hmac`/`hashlib`/`secrets`).

---

## 5. Arquitetura proposta

O módulo segue a organização existente: `app/integracoes/{models,schemas,service,router}.py` com subconjuntos para `outbox`, `webhooks`, `api_tokens`, `automations`, `workers`, `adapters`, `tasks`, `exceptions`.

### 5.1 Diagrama de arquitetura

```mermaid
graph TD
    subgraph "Módulos existentes do MarcaConsulta"
        AG[Agendamento]
        AT[Atendimento]
        PA[Pacientes]
        PG[Pagamentos]
        NO[Notificações]
        AU[Auditoria]
    end

    subgraph "Central de Integrações"
        OUT[Transactional Outbox<br/>eventos_saida]
        EV[Eventos de negócio]
        WH[Webhooks + HMAC]
        TK[Tokens de API + escopos]
        AU[Automações]
        WR[Worker<br/>processamento assíncrono]
        EX[API externa v1]
    end

    subgraph "Externo"
        CLIENT[Sistemas clientes<br/>da API externa]
        WEB[Destinos de webhook]
    end

    AG -->|evento após commit| OUT
    AT -->|evento após commit| OUT
    PA -->|evento após commit| OUT
    PG -->|evento após commit| OUT
    NO -->|evento após commit| OUT

    OUT -->|reserva SKIP LOCKED| WR
    WR -->|entrega| WH
    WH -->|HTTP POST| WEB
    TK -->|validação| EX
    AU -->|disparo por evento| WR
    EX -->|consulta/operação| AG
    EX -->|consulta/operação| AT
    EX -->|consulta/operação| PA

    OUT --> AU
    AU -->|registro| AU

    OUT -.->|auditoria| AU
    TK -.->|auditoria| AU
    WH -.->|auditoria| AU
```

### 5.2 Fluxo de eventos (outbox)

```mermaid
sequenceDiagram
    participant M as Módulo de negócio
    participant TX as Transação DB
    participant OB as Outbox (eventos_saida)
    participant WR as Worker
    participant WH as Webhook
    participant EX as Sistema externo

    M->>TX: Iniciar transação (alteração de negócio)
    M->>OB: Registrar evento de saída (mesma sessão)
    TX-->>M: Commit (negócio + evento atômicos)
    WR->>OB: Reservar eventos pendentes (FOR UPDATE SKIP LOCKED)
    WR->>WH: Entregar evento
    WH->>EX: HTTP POST assinado HMAC
    EX-->>WH: Resposta HTTP
    WH->>WR: Registrar entrega (sucesso/falha)
    WR->>OB: Marcar evento como processado ou falhado
```

### 5.3 Processamento de entregas com retry

```mermaid
stateDiagram-v2
    [*] --> Pendente
    Pendente --> EmProcessamento : reserva
    EmProcessamento --> Entregue : HTTP 2xx
    EmProcessamento --> AguardandoNovaTentativa : HTTP erro / timeout
    AguardandoNovaTentativa --> EmProcessamento : backoff expirado
    AguardandoNovaTentativa --> Falhou : esgotou tentativas
    EmProcessamento --> Falhou : erro crítico
    Falhou --> [*] : reprocessamento manual
    Pendente --> Suspenso : webhook desativado
```

---

## 6. Integração com os módulos atuais

Os eventos são emitidos nos pontos de transação dos módulos existentes, após o commit, reutilizando seus casos de uso sem duplicar responsabilidades:

| Módulo | Evento | Ponto de emissão |
|--------|--------|------------------|
| agendamento | `appointment.created`, `appointment.confirmed`, `appointment.cancelled`, `appointment.rescheduled`, `appointment.completed`, `appointment.no_show` | após salvar consulta |
| atendimento | `attendance.checkin_completed`, `attendance.started`, `attendance.completed` | após check-in/início/conclusão |
| pacientes | `patient.created`, `patient.updated` | após cadastro/atualização de usuário paciente |
| pagamentos/caixa | `payment.created`, `payment.confirmed`, `payment.refunded`, `cashbox.closed` | após confirmação de pagamento/fechamento de caixa |
| notificações | `notification.sent`, `notification.failed` | após envio/falha de notificação |

Quando um módulo citado não existir no repositório, o evento correspondente não será implementado (não se cria evento sem origem real).

A integração usa um serviço de eventos que grava no outbox dentro da mesma transação SQLAlchemy do módulo emissor, via `db.add(evento_saida)` antes do `commit`.

---

## 7. Modelagem de banco de dados

Todas as tabelas prefixadas `integracoes_*`. Campos de auditoria (`criado_em`, `atualizado_em` com `server_default=func.now()`). Chaves estrangeiras com `ondelete` apropriado. Índices para consultas frequentes. Isolamento por clínica via `unidade_id`/`clinica_id` quando aplicável.

### 7.1 Entidades e relacionamentos

```mermaid
erDiagram
    integracoes_token_api ||--o{ integracoes_entrega_webhook : gera
    integracoes_webhook ||--o{ integracoes_entrega_webhook : possui
    integracoes_evento_saida ||--o{ integracoes_entrega_webhook : origina
    integracoes_automacao ||--o{ integracoes_execucao_automacao : executa
    integracoes_evento_saida ||--o{ integracoes_execucao_automacao : dispara
    usuarios ||--o{ integracoes_token_api : possui
    unidades ||--o{ integracoes_token_api : pertence
    unidades ||--o{ integracoes_webhook : pertence
    unidades ||--o{ integracoes_automacao : pertence
```

Entidades:

- `integracoes_token_api` — tokens de API (id, usuario_id, unidade_id, nome, finalidade, escopos JSONB, token_hash, expira_em, revogado_em, ultimo_uso_em, ativo, criado_em).
- `integracoes_escopo` — catálogo de escopos disponíveis (codigo, descricao, recurso, ação).
- `integracoes_webhook` — webhooks (id, unidade_id, nome, descricao, url, eventos JSONB, segredo_criptografado, ativo, criado_em, atualizado_em, ultimo_envio_em).
- `integracoes_assinatura_evento` — versão do contrato de assinatura de eventos.
- `integracoes_evento_saida` — eventos de saída/outbox (id, nome_evento, versao_contrato, ocorrido_em, unidade_id, entidade_origem_id, tipo_entidade_origem, correlacao_id, causalidade_id, chave_idempotencia, dados JSONB, metadados JSONB, situacao, processado_em, tentativas, erro_tecnico).
- `integracoes_entrega_webhook` — entregas (id, webhook_id, evento_saida_id, status_http, resposta_resumo, duracao_ms, quantidade_tentativas, proxima_tentativa_em, erro_tecnico, situacao, criado_em).
- `integracoes_tentativa_entrega` — tentativas individuais (id, entrega_id, status_http, duracao_ms, erro_tecnico, criado_em).
- `integracoes_automacao` — regras de automação (id, unidade_id, nome, descricao, evento_disparador, ativo, criado_em, atualizado_em).
- `integracoes_condicao_automacao` — condições (id, automacao_id, campo, operador, valor, ordenacao).
- `integracoes_acao_automacao` — ações (id, automacao_id, tipo, parametros JSONB, ordenacao).
- `integracoes_execucao_automacao` — execuções (id, automacao_id, evento_saida_id, inicio_em, fim_em, situacao, condicoes_avaliadas JSONB, acoes_executadas JSONB, resultados JSONB, erros JSONB, tentativas, duracao_ms, correlacao_id).
- `integracoes_tarefa_assíncrona` — tarefas do worker (id, tipo, payload JSONB, status, reservada_por, reservada_ate, tentativas, proxima_execucao_em, erro, criado_em, concluida_em).
- `integracoes_configuracao` — configurações gerais (chave, valor JSONB).

---

## 8. Fluxos de negócio

### 8.1 Emissão de evento (outbox)

1. Módulo de negócio inicia transação.
2. Executa alteração de negócio (ex.: criar agendamento).
3. Chama `service_eventos.registrar(db, nome_evento, ...)` que adiciona `EventoSaida` à sessão.
4. Commit da transação persiste negócio + evento atômicos.
5. Worker reserva o evento (`FOR UPDATE SKIP LOCKED`), processa e entrega.
6. Sucesso marca `processado_em`; falha incrementa tentativas e agenda retry.

### 8.2 Criação de token de API

1. Admin/recepção autenticado solicita criação com nome, finalidade, escopos, validade e unidade.
2. Sistema gera token com `secrets.token_urlsafe`, armazena `hash_token(token)` (SHA-256), exibe o valor puro somente na resposta de criação.
3. Auditoria registra `integracoes.token_criado`.

### 8.3 Uso de token na API externa

1. Cliente envia `Authorization: Bearer <token>`.
2. Middleware compara hash do token recebido com `token_hash` armazenado.
3. Verifica expiração, revogação, ativo, escopo necessário para o endpoint.
4. Registra `ultimo_uso_em` sem expor o segredo.
5. Auditoria registra uso.

### 8.4 Entrega de webhook

1. Evento de saída processado pelo worker.
2. Para cada webhook inscrito no evento e unidade, cria `EntregaWebhook`.
3. Worker envia POST assinado HMAC-SHA256 com cabeçalhos.
4. Registra status HTTP, resumo da resposta, duração, tentativa.
5. Em falha, backoff exponencial com jitter até esgotar tentativas → `falhou`.
6. Reprocessamento manual respeita idempotência.

### 8.5 Execução de automação

1. Evento de saída corresponde ao gatilho de uma automação ativa.
2. Worker avalia condições (estrutura validada, operadores permitidos).
3. Se condições atendidas, executa ações ordenadas.
4. Registra execução com início/fim, situação, condições, ações, resultados, erros.
5. Prevenção de ciclo: uma automação não pode disparar a si mesma em cadeia infinita (controle de correlação e profundidade).

---

## 9. Endpoints da API

Todos sob o prefixo existente `/api`, agrupados sob tag `integracoes`. A API externa versionada vive em `/api/v1/integracoes/...`.

### Gerenciamento (admin/recepção/profissional conforme permissão)

| Método | Caminho | Descrição |
|--------|---------|-----------|
| GET | `/api/integracoes/dashboard` | Indicadores consolidados |
| GET | `/api/integracoes/eventos` | Catálogo de eventos com filtros |
| GET | `/api/integracoes/eventos/{id}` | Detalhe de um evento |
| POST | `/api/integracoes/tokens` | Criar token de API |
| GET | `/api/integracoes/tokens` | Listar tokens (sem hash) |
| POST | `/api/integracoes/tokens/{id}/revogar` | Revogar token |
| POST | `/api/integracoes/webhooks` | Criar webhook |
| GET | `/api/integracoes/webhooks` | Listar webhooks |
| PATCH | `/api/integracoes/webhooks/{id}` | Editar webhook |
| POST | `/api/integracoes/webhooks/{id}/ativar` \| `/desativar` | Ativar/desativar |
| POST | `/api/integracoes/webhooks/{id}/testar` | Testar conexão |
| GET | `/api/integracoes/webhooks/{id}/entregas` | Histórico de entregas |
| POST | `/api/integracoes/webhooks/{id}/entregas/{entregaId}/reenviar` | Reenviar entrega |
| POST | `/api/integracoes/automacoes` | Criar automação |
| GET | `/api/integracoes/automacoes` | Listar automações |
| PATCH | `/api/integracoes/automacoes/{id}` | Editar automação |
| POST | `/api/integracoes/automacoes/{id}/ativar` \| `/desativar` | Ativar/desativar |
| GET | `/api/integracoes/automacoes/{id}/execucoes` | Execuções |
| POST | `/api/integracoes/automacoes/{id}/testar` | Testar sem efeitos reais |

### API externa versionada (autenticada por token de API com escopos)

| Método | Caminho | Escopo |
|--------|---------|--------|
| GET | `/api/v1/integracoes/agendamentos` | `appointments:read` |
| GET | `/api/v1/integracoes/agendamentos/{id}` | `appointments:read` |
| POST | `/api/v1/integracoes/agendamentos` | `appointments:write` |
| POST | `/api/v1/integracoes/agendamentos/{id}/cancelar` | `appointments:write` |
| GET | `/api/v1/integracoes/disponibilidade` | `availability:read` |
| GET | `/api/v1/integracoes/pacientes` | `patients:read` |
| GET | `/api/v1/integracoes/profissionais` | `professionals:read` |
| GET | `/api/v1/integracoes/unidades` | `clinics:read` |
| GET | `/api/v1/integracoes/eventos` | `events:read` |
| GET | `/api/v1/integracoes/pagamentos` | `payments:read` |
| GET | `/api/v1/integracoes/operacoes/{id}/situacao` | `appointments:read` |

Respostas padronizadas com `detail`, paginação `Pagina[T]`, erros padronizados via `ErroDominio`. OpenAPI automático do FastAPI. Limites de requisição por token. Logs sem tokens. Auditoria de uso.

---

## 10. Contratos de eventos

### Estrutura do evento de saída (JSONB `dados`)

```json
{
  "id": "evt_...",
  "nome": "appointment.created",
  "versao": "1.0",
  "ocorrido_em": "2026-11-30T10:00:00Z",
  "unidade_id": 1,
  "entidade_origem": "consulta",
  "entidade_origem_id": 42,
  "correlacao_id": "...",
  "causalidade_id": null,
  "chave_idempotencia": "...",
  "dados": { ... },
  "metadados": { "usuario_id": 7, "ip": null }
}
```

### Eventos do catálogo (somente os cujos fluxos existem)

- `appointment.created`, `appointment.confirmed`, `appointment.cancelled`, `appointment.rescheduled`, `appointment.completed`, `appointment.no_show`
- `attendance.checkin_completed`, `attendance.started`, `attendance.completed`
- `patient.created`, `patient.updated`
- `payment.created`, `payment.confirmed`, `payment.refunded`, `cashbox.closed`
- `notification.sent`, `notification.failed`

### Cabeçalhos de webhook

- `X-Evento-Id`, `X-Evento-Timestamp`, `X-Assinatura` (HMAC-SHA256 hex), `X-Versao-Contrato`
- Timestamp participa da assinatura (anti-replay, tolerância configurável, ex.: 5 min).

---

## 11. Estratégia de autenticação e autorização

- Tokens de API são credenciais distintas da sessão JWT do usuário.
- Validação: comparar `hash_token(token_recebido)` com `token_hash` armazenado (SHA-256, mesma função de `app/core/seguranca.py`).
- Verificar `ativo`, `expira_em`, `revogado_em`, `unidade_id` (isolamento por clínica).
- Verificar escopo exigido pelo endpoint (`escopos` JSONB contém o escopo exigido).
- Endpoints de gestão (criar token, webhook, automação) usam `exige_perfil("admin", "recepcao")` ou perfil apropriado.
- API externa usa dependência própria que autentica pelo token de API, não pelo JWT de usuário.
- Nunca incluir tokens nos logs.

---

## 12. Estratégia de isolamento por clínica

- Todo token de API está vinculado a uma `unidade_id` (ou nulo para nível sistema, apenas admin).
- Todo webhook está vinculado a uma `unidade_id`.
- Toda automação está vinculada a uma `unidade_id`.
- Eventos de saída carregam `unidade_id`.
- Consultas de listagem filtram por unidade do usuário logado, exceto admin que vê todas.
- API externa escopada pelo token: o token só enxerga dados de sua unidade.

---

## 13. Segurança dos tokens e segredos

- Tokens gerados com `secrets.token_urlsafe` (entropia criptográfica).
- Somente hash SHA-256 armazenado (`hash_token`, já existente).
- Token puro exibido somente na resposta de criação; nunca depois.
- Nunca armazenar token puro; nunca logar token.
- Segredo de assinatura de webhook: armazenar criptografado. Como `cryptography` não é dependência do projeto, usar HMAC com uma chave derivada de `JWT_SECRET` (variável de ambiente) + segredo do webhook; se a chave de ambiente não estiver configurada, erro de configuração seguro impede criação de segredos não protegidos.
- Expiração e revogação implementadas.

---

## 14. Estratégia de processamento assíncrono

Não há Redis/Celery/RQ no repositório. Implementar worker durável sobre PostgreSQL:

- Tabela `integracoes_tarefa_assíncrona` como fila durável.
- Worker reserva tarefas com `SELECT ... FOR UPDATE SKIP LOCKED` (evita concorrência indevida entre múltiplos workers).
- Processa outbox, entregas de webhook, execuções de automação.
- Encerramento gracioso (SIGTERM finaliza tarefa em andamento).
- Recupera tarefas interrompidas (reserva expirada).
- Logs estruturados.
- Executável independentemente da API (`python -m app.integracoes.worker` ou script).
- Configuração por variáveis de ambiente.

---

## 15. Retentativas e tratamento de falhas

- Entregas de webhook: backoff exponencial com limite configurável e jitter.
- Máximo de tentativas configurável (ex.: 5). Após esgotar → `falhou`, reprocessamento manual.
- Outbox: evento que falha repetidamente vai para situação de erro e é monitorado; não bloqueia outros eventos (`SKIP LOCKED`).
- Execuções de automação: tentativas registradas, erros capturados, não travam o worker.
- Uma entrega não é bem-sucedida só por abrir conexão; validar resposta HTTP segundo política (2xx = sucesso).

---

## 16. Idempotência

- Cada evento de saída tem `chave_idempotencia`.
- Entregas de webhook respetam a chave: reenviar entrega com mesma chave não duplica efeito no receptor (cabeçalho `X-Chave-Idempotencia`).
- Reprocessamento manual de entregas falhadas respeita idempotência.
- Tokens: criação de token com mesmo nome+finalidade+unidade permitido (múltiplos tokens), mas cada um tem hash único.

---

## 17. Auditoria

Integrado a `app.auditoria.RegistroAuditoria`, na mesma transação da operação:

- `integracoes.token_criado`, `integracoes.token_revogado`, `integracoes.token_escopo_alterado`
- `integracoes.webhook_criado`, `integracoes.webhook_alterado`, `integracoes.webhook_ativado`, `integracoes.webhook_desativado`, `integracoes.webhook_segredo_alterado`
- `integracoes.automacao_criada`, `integracoes.automacao_alterada`, `integracoes.automacao_ativada`, `integracoes.automacao_desativada`
- `integracoes.execucao_manual`, `integracoes.reprocessamento`
- `integracoes.alteracao_administrativa`, `integracoes.falha_seguranca`

Cada registro: usuário responsável, clínica (unidade), operação, horário, resultado. Usuários comuns não podem apagar/modificar auditoria (somente leitura no router de auditoria existente).

---

## 18. Interface e experiência do usuário

Área administrativa `src/features/integracoes/` integrada ao Layout existente (menu para admin/recepção). Páginas:

- Painel geral (indicadores reais, atividades recentes, falhas).
- Eventos (catálogo, filtros, detalhes seguros — sem dados clínicos sensíveis).
- Tokens de API (listagem, criação com exibição única do segredo, escopos, validade, revogação, último uso).
- Webhooks (listagem, cadastro, edição, eventos assinados, teste, ativação/desativação, histórico de entregas, reenvio).
- Automações (listagem, criação, edição de gatilho/condições/ações, ativação/desativação, histórico de execuções).
- Monitoramento (fila, tarefas, entregas, execuções, falhas, filtros, detalhes técnicos protegidos).

Requisitos de UX: responsivo, tema claro/escuro, estados de carregamento/vazio/erro, validação de formulários, confirmações para operações destrutivas, impedir ações duplicadas, feedback, paginação, filtros, acessibilidade. Sem dados fictícios. Sem botões sem ação.

---

## 19. Testes

### Backend (pytest)

Tokens: criação, somente hash armazenado, segredo uma única vez, autenticação, expirado, revogado, escopo permitido/negado, isolamento por clínica.

Eventos/outbox: geração, persistência transacional, processamento, falha, recuperação, idempotência, concorrência (SKIP LOCKED), duplicidade, ordenação.

Webhooks: cadastro, atualização, assinatura HMAC, validação de timestamp, entrega bem-sucedida, timeout, erro HTTP, retentativa, esgotamento, reprocessamento, proteção SSRF, bloqueio de destinos proibidos, isolamento por clínica.

Automações: criação, edição, validação de condições, disparo pelo evento correto, execução de ações, ação inválida, erro de processamento, idempotência, prevenção de ciclos, permissões.

API externa: autenticação, escopos, paginação, filtros, validações, respostas, erros, limitação de requisições, isolamento entre clínicas, proteção de dados sensíveis.

Workers: reserva de tarefas, concorrência, recuperação após interrupção, finalização, retentativa, encerramento gracioso.

### Frontend (Vitest)

Renderização das páginas, carregamento, estados vazios, erros, formulários, validações, criação/revogação de tokens, criação/edição de webhooks, configuração de eventos, criação/edição de automações, filtros, paginação, confirmações, permissões, navegação. Mocks adequados; não substituem testes de integração reais do backend.

---

## 20. Observabilidade

- Logs estruturados do worker (tarefa, situação, duração, erro).
- Métricas reais do banco no dashboard (não simuladas).
- Endpoint de health existente (`/api/health`) continua funcionando.
- Erros de entrega registrados com `erro_tecnico` (sem segredos).
- Retenção de histórico e logs conforme requisitos legais (LGPD) — dados pessoais minimizados nos payloads.

---

## 21. Estratégia de migração

- Migration Alembic nova, baseada no head `f7a1b2c3d4e5f6a7`.
- `upgrade()` cria todas as tabelas `integracoes_*` com índices, chaves estrangeiras, restrições.
- `downgrade()` dropa as tabelas na ordem inversa.
- Não alterar migrations antigas. Não alterar tabelas existentes.
- Registrar modelos em `app/modelos.py` para que o Alembic detecte as novas tabelas.
- Teste de upgrade/downgrade.

---

## 22. Compatibilidade com funcionalidades existentes

- Reusa `app.core.db.Base`, `get_db`, `agora_utc`, `Relogio`, `hash_token`, `exige_perfil`, `RegistroAuditoria`, `paginar`, `ErroDominio`.
- Routers registrados em `app/main.py` com prefixo `/api`.
- Não altera rotas, modelos ou serviços existentes.
- Eventos são emitidos sem modificar o comportamento externo dos módulos existentes (adição de `db.add(EventoSaida)` na transação).
- Frontend reusa `api()` do shared, `AuthProvider`, `Layout`, `Paginacao`, componentes de UI existentes.

---

## 23. Critérios de aceite

1. SPEC documentada e versionada.
2. Banco possui as tabelas e relações necessárias (migration aplicável).
3. Migrations válidas (upgrade/downgrade).
4. API externa funcional (endpoints respondem com autenticação por token).
5. Tokens armazenados com hash (não texto puro), segredo exibido uma vez.
6. Escopos efetivamente aplicados.
7. Eventos reais do sistema registrados no outbox.
8. Outbox funciona (reserva, processamento, sucesso/falha).
9. Webhooks entregues e assinados HMAC-SHA256.
10. Retentativas funcionam (backoff, esgotamento, reprocessamento).
11. Proteção SSRF implementada (bloqueio de destinos proibidos).
12. Automações configuráveis e executáveis.
13. Worker funciona de forma independente e durável.
14. Auditoria integrada.
15. Isolamento por clínica garantido.
16. Interface conectada ao backend.
17. Sem botões sem ação.
18. Sem dados simulados apresentados como reais.
19. Testes relevantes implementados e executados.
20. Build do frontend funcionando.
21. Funcionalidades antigas continuam operacionais.
22. Documentação operacional atualizada.

---

## 24. Plano de implementação dividido em etapas

1. Escrever e commitar a SPEC (este documento).
2. Criar migration Alembic e modelos; registrar em `app/modelos.py`; testar upgrade/downgrade.
3. Criar schemas Pydantic.
4. Implementar serviços de domínio (tokens, outbox, webhooks, entregas, automações, API externa).
5. Implementar router e registrar em `app/main.py`.
6. Integrar eventos aos módulos existentes (agendamento, atendimento, pacientes, pagamentos, notificações).
7. Implementar worker (processamento assíncrono durável sobre PostgreSQL).
8. Implementar frontend (`src/features/integracoes/` + rotas).
9. Escrever testes backend e frontend.
10. Atualizar documentação operacional.
11. Executar validações completas (pytest, npm test, build, lint, tipagem, migrations).
12. Corrigir problemas encontrados.
13. Revisão final de segurança e regressões.
14. Commit da implementação (arquivos específicos, sem push).

---

## 25. Limitações técnicas encontradas e soluções

- **Não há `cryptography` instalado**: solução — usar stdlib `hmac`, `hashlib`, `secrets`. Hash de tokens com SHA-256 (mesmo padrão de `app/core/seguranca.py`). Segredo de webhook derivado com HMAC sobre `JWT_SECRET`; se `JWT_SECRET` não estiver definido, erro de configuração seguro impede criação de segredos.
- **Não há Redis/Celery**: solução — worker durável sobre PostgreSQL com `FOR UPDATE SKIP LOCKED`.
- **Frontend build existe em `dist/`**: o build será regenerado com `npm run build` (tsc + vite).
- **Não expor dados clínicos sensíveis**: endpoints genéricos da API externa não retornam prontuários/anamneses/documentos; payloads de evento minimizados.

---

## 26. Diagrama de implantação (worker)

```mermaid
graph TD
    API[API FastAPI<br/>uvicorn] --> DB[(PostgreSQL)]
    WR[Worker Python<br/>processo independente] --> DB
    WR -->|HTTP POST| EXT[Sistemas externos<br/>webhooks]
    CLIENT[Clientes da API externa] --> API
    ADM[Admin navegador] --> API
    DB --> OUT[tabela integracoes_*]
    style WR fill:#e1f5e1
    style API fill:#e1e5f5
```

---

*Fim da especificação.*
