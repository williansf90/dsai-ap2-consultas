# MarcaConsulta

**Sistema web de gestão de clínicas e marcação de consultas**, desenvolvido com apoio de
agentes de IA seguindo Spec-Driven Development (spec → plano → tarefas → código).
O MarcaConsulta evoluiu a partir do projeto da Atividade Prática 1 (AP1) de
*Desenvolvimento de Software Apoiado por IA* (UFPA, 2026.4, Prof. Gustavo Pinto) e é o
repositório da Atividade Prática 2 (AP2), que continua e expande o sistema.

## Sumário

1. [Identificação do projeto](#1-identificação-do-projeto)
2. [Apresentação](#2-apresentação)
3. [Objetivos](#3-objetivos)
4. [Atendimento aos requisitos da atividade](#4-atendimento-aos-requisitos-da-atividade)
5. [Funcionalidades](#5-funcionalidades)
6. [Arquitetura](#6-arquitetura)
7. [Tecnologias utilizadas](#7-tecnologias-utilizadas)
8. [Estrutura do projeto](#8-estrutura-do-projeto)
9. [Banco de dados e migrations](#9-banco-de-dados-e-migrations)
10. [Instalação e execução](#10-instalação-e-execução)
11. [Variáveis de ambiente](#11-variáveis-de-ambiente)
12. [Testes](#12-testes)
13. [Demonstração e imagens](#13-demonstração-e-imagens)
14. [Deploy e execução em produção](#14-deploy-e-execução-em-produção)
15. [Segurança e privacidade](#15-segurança-e-privacidade)
16. [Evolução desde o fork](#16-evolução-desde-o-fork)
17. [Comparação quantitativa](#17-comparação-quantitativa)
18. [Limitações e funcionalidades futuras](#18-limitações-e-funcionalidades-futuras)
19. [Créditos e origem](#19-créditos-e-origem)
20. [Licença](#20-licença)

## 1. Identificação do projeto

| Campo | Valor |
|---|---|
| **Nome** | MarcaConsulta |
| **Tipo** | Aplicação web (backend + frontend + workers) |
| **Finalidade** | Gestão de clínicas: agendamento de consultas, agenda de profissionais, check-in, prontuário (MVP), financeiro, convênios, estoque e integrações |
| **Contexto acadêmico** | Atividade Prática de *Desenvolvimento de Software Apoiado por IA* — UFPA, 2026.4, Prof. Gustavo Pinto |
| **Origem** | Fork do projeto da AP1 ([`LeidySts/dsai-ap1-consultas`](https://github.com/LeidySts/dsai-ap1-consultas)); este repositório é a evolução da AP2 |
| **Repositório** | <https://github.com/williansf90/dsai-ap2-consultas> (branch `main`) |
| **Publicação** | Render, blueprint em [`render.yaml`](render.yaml) |

## 2. Apresentação

Clínicas pequenas ainda marcam consultas por telefone ou WhatsApp, o que gera horários
duplicados, faltas sem aviso e nenhuma visão de ocupação. O MarcaConsulta resolve isso com
uma agenda única, regras claras de marcação, lembretes automáticos e uma fila de
atendimento organizada.

O sistema atende quatro perfis:

- **Paciente**: busca profissionais por especialidade, vê horários livres reais, marca,
  remarca e cancela consultas, acompanha o histórico, responde a anamnese pré-consulta,
  assina termos de consentimento e avalia o atendimento.
- **Profissional**: define disponibilidade, vê a agenda do dia e da semana, realiza o
  atendimento (check-in, chamada, finalização com anotação clínica) e acompanha o
  prontuário e o painel de indicadores.
- **Recepção**: marca em nome de pacientes, faz check-in, gerencia a fila do dia, o
  painel de chamadas, o caixa e os pagamentos.
- **Administrador**: cadastra clínica, unidades, especialidades, profissionais,
  convênios e feriados, acompanha relatórios de gestão e financeiros, audita operações e
  gerencia estoque, faturamento TISS e integrações.

## 3. Objetivos

**Objetivo geral (da atividade):** construir uma aplicação web não trivial com um agente
de IA, seguindo o fluxo spec → plano → tarefas → código, com histórico de prompts
preservado, publicação em URL pública e documentação completa — e, na AP2, evoluir esse
sistema com novas partes, cada uma especificada antes do código.

**Objetivos específicos (do sistema):**

- Eliminar conflitos de agenda com uma fonte única de horários e controle de
  concorrência na marcação.
- Reduzir faltas com lembretes e confirmação de consulta.
- Organizar o atendimento presencial (check-in, fila do dia, chamada, comprovante).
- Registrar o atendimento clínico (anotação, prontuário MVP, anamnese, documentos e
  termos de consentimento) com trilha de auditoria.
- Gerenciar o financeiro da clínica (pagamentos, caixa, repasses, relatórios,
  faturamento de convênios com TISS e glosas).
- Controlar estoque, compras e insumos clínicos com rastreabilidade.
- Expor o sistema a integrações externas de forma controlada (API versionada, tokens
  com escopo, webhooks assinados, automações e outbox).

## 4. Atendimento aos requisitos da atividade

O enunciado original (AP1) não está anexado ao repositório; os requisitos abaixo foram
extraídos do registro da sessão inicial de planejamento, que resume o documento da
atividade ([`prompts/sessoes/2026-09-30-0005-claude.md`](prompts/sessoes/2026-09-30-0005-claude.md)).
A situação reflete o estado atual deste repositório (AP2).

| # | Requisito da atividade | Implementação correspondente | Situação | Evidência |
|---|---|---|---|---|
| R1 | Dupla definida e repositório público novo no GitHub | Repositório público `dsai-ap1-consultas` (AP1) e fork `dsai-ap2-consultas` (AP2) | Atendido | Remotes `origin`/`upstream`; histórico |
| R2 | Estrutura de pastas `README.md`, `SPEC/`, `src/`, `tests/`, `prompts/sessoes/` | Presente desde o primeiro commit e mantida | Atendido | Estrutura do repositório |
| R3 | Specs antes do código, com "O quê e por quê", "Critérios de aceitação" e "Fora do escopo" | 36 specs datadas; cada parte commitou a spec antes do código | Atendido | [`SPEC/`](SPEC/); ordem dos commits |
| R4 | Implementação por partes, commits pequenos com trailers `Agent`/`Spec` | 131 commits; trailers mantidos em toda a evolução | Atendido | `git log` |
| R5 | Sem squash, rebase do que foi enviado ou `push --force` | Histórico linear preservado; regra registrada no AGENTS.md | Atendido | Histórico; [`AGENTS.md`](AGENTS.md) |
| R6 | Exportar cada sessão de prompts para `prompts/sessoes/`, sem segredos | A sessão inicial da AP1 está exportada (`.md` e `.jsonl`); as sessões da evolução AP2 não foram exportadas | Parcialmente atendido | [`prompts/sessoes/`](prompts/sessoes/) |
| R7 | Publicação em URL pública | Deploy no Render com blueprint versionado; validado em produção na AP1 | Atendido | [`render.yaml`](render.yaml); seção [Deploy](#14-deploy-e-execução-em-produção) |
| R8 | Contagem com `cloc` no README (mínimo de 100 mil linhas registrado no enunciado), separando linhas de teste | Contagem reproduzível com cloc 2.10; **61.132 linhas medidas em 30/11/2026 — abaixo do mínimo registrado de 100 mil** | Parcialmente atendido | [`docs/RELATORIO-EVOLUCAO-CODIGO.md`](docs/RELATORIO-EVOLUCAO-CODIGO.md) |
| R9 | README completo: URL, dupla, stack, como rodar, ferramentas e modelos, saída do cloc | Este documento | Atendido | Seções 1, 7, 10, 17, 19 |
| R10 | Apresentação: aplicação ao vivo, spec em 1 minuto, 3 prompts e números | Atividade presencial da AP1; sem registro verificável neste repositório | Não verificável | — |

## 5. Funcionalidades

Tudo o que está listado abaixo existe no código (backend, frontend e testes) e está
registrado nos commits indicados. O que está parcial ou fora de escopo está marcado
explicitamente.

### 5.1. Gestão de clínicas e profissionais

- Unidades, especialidades, tipos de consulta, profissionais e feriados (CRUD de
  administração, com desativação protegida quando há consultas futuras).
- Vínculos de recepção a unidades; associação de convênios a unidades e profissionais.
- Permissões por perfil em toda a API (403 para perfil não autorizado).

### 5.2. Agendamento e atendimento

- Busca pública com filtros, próximo horário livre, ordenação e paginação.
- Marcação com bloqueio (`SELECT ... FOR UPDATE`) e índice único anti-duplicação;
  remarcação e cancelamento com histórico de status e regras de prazo.
- Agendas de profissionais (dia/semana), grades, bloqueios e disponibilidade.
- **Agendamentos recorrentes**: séries com ocorrências individuais, edição por
  ocorrência, conflitos e histórico por consulta (29–30/11).
- **Check-in e atendimento**: janela de check-in, chamada do paciente, finalização com
  anotação clínica, falta manual, fila do dia por unidade e comprovante em PDF.
- **Lista de espera inteligente** (v1): notifica e converte em consulta quando abre
  horário (17/11).
- **Exportação de consultas para calendário** (iCal).
- **Painel de chamadas da recepção** e **seleção de horários por dia com calendário**.
- **Lembretes e confirmação de consulta** (cron `python -m app.lembretes`).

### 5.3. Pacientes e prontuário eletrônico

- Cadastro de pacientes, carteirinhas de convênio e perfil.
- **Prontuário eletrônico (PEP MVP)**: histórico de consultas com filtro por período,
  detalhe do atendimento e anotação clínica sob política de visibilidade; cada acesso é
  auditado. *Fora do escopo (registrado nas specs): prontuário estruturado (CID,
  prescrição, evolução).*
- **Anamnese digital pré-consulta** respondida pelo paciente antes do atendimento.
- **Documentos e exames**: anexos por atendimento com controle de acesso e download.
- **Termos de consentimento**: versões publicadas, aceite eletrônico por paciente e
  histórico de aceites.

### 5.4. Financeiro

- Pagamentos por consulta (cartão, Pix, dinheiro) com status `pendente`/`pago`/
  `estornado`; estorno automático no cancelamento; pagamento simulado (sem gateway real).
- Caixa do dia por unidade, com código Pix e pendentes.
- **Repasses profissionais**: cálculo de comissões por produção e período.
- **Relatórios financeiros** (receitas, estornos, pendências).
- **Faturamento de convênios (ciclo TISS)**: tabelas de honorários e catálogo TUSS
  (importação em lote), autorizações, guias, lotes (fechamento/reabertura/associação),
  glosas, recursos, recebimentos e conciliação, com auditoria na mesma transação.
  *Observação: o motor TISS de geração/leitura/validação de XML consta do plano
  ([`PLAN.md`](PLAN.md)) mas não está no código commitado — ver seção 18.*

### 5.5. Convênios

- Cadastro de convênios (código ANS) e planos, associação a unidades/profissionais.
- Carteirinhas do paciente com validação de compatibilidade no agendamento.
- Consulta por convênio sem cobrança ao paciente (`preco_centavos = 0`).
- Faturamento ao convênio na parte de faturamento (seção 5.4). *Fora do escopo:
  integração real com operadoras.*

### 5.6. Notificações e comunicação

- Central de notificações internas com templates (marcação, remarcação, cancelamento
  pela clínica, lembrete) e sino com contador no cabeçalho.
- Avaliações do paciente com reputação real do profissional (nota e total exibidos na
  busca) e painel de avaliações.
- Eventos de negócio publicados pela Central de Integrações (seção 5.9).

### 5.7. Auditoria e segurança

- **Trilha de auditoria imutável** (somente leitura): operações de pagamento,
  agendamento, atendimento, faturamento, estoque, integrações e acesso ao prontuário;
  filtros por período, usuário e unidade, com visibilidade por vínculo de recepção.
- Autenticação JWT com renovação, bloqueio por tentativas e perfis.
- Isolamento de dados por unidade/clínica nas consultas e relatórios.

### 5.8. Estoque, compras e insumos clínicos

Implementado integralmente (30/11): produtos, categorias, fornecedores, saldo por
unidade, lotes com validade e FEFO, entradas, saídas, ajustes, reservas,
transferências, recebimentos de pedidos (parcial), requisições e aprovações, inventário
com divergências, kits, consumo, devolução, rastreabilidade, prevenção de saldo
negativo, idempotência, concorrência e relatórios.

### 5.9. Central de Integrações e Automações

Implementada (30/11) com o escopo da
[`SPEC/2026-11-30-central-integracoes-automacoes.md`](SPEC/2026-11-30-central-integracoes-automacoes.md):

- **API externa versionada** `/api/v1/integracoes/` (agendamentos, disponibilidade,
  pacientes, profissionais, unidades, eventos, pagamentos, situação de operações) com
  tokens de API de hash SHA-256, escopos granulares, expiração e revogação.
- **Eventos de negócio** com catálogo, correlação e idempotência.
- **Transactional Outbox** com reserva `FOR UPDATE SKIP LOCKED`, retentativas com
  backoff exponencial e recuperação de processamentos interrompidos.
- **Webhooks** com assinatura HMAC-SHA256, timestamp anti-replay, proteção contra SSRF
  (bloqueio de localhost/redes privadas/metadados de nuvem), histórico de entregas,
  reenvio e pausa.
- **Automações** (gatilho → condições validadas → ações restritas a operações
  existentes) com execuções, erros, teste e reprocessamento.
- **Worker durável** executável com `python -m app.integracoes.worker` (encerramento
  gracioso, recuperação, concorrência controlada).
- **Painel administrativo** com indicadores reais do banco e auditoria das operações.

*Observações:* o worker não está configurado no blueprint do Render (ver seção 14);
limites de requisição por cliente citados na spec não foram implementados (não há
middleware de rate limiting no código).

### 5.10. Experiência e melhorias visuais (27–30/11)

- **Landing Page pública** com hero, especialidades e profissionais reais (foto, nota,
  total de avaliações), horários livres e agendamento com cadastro preservando a
  seleção.
- **Design system em CSS puro** (tokens, tipografia Inter, botões com estados
  explícitos, campos, tabelas, modais, alertas, abas) em
  [`src/frontend/src/estilos.css`](src/frontend/src/estilos.css).
- **Temas claro e escuro** com alternância persistente.
- **Modernização visual** de todas as áreas autenticadas (paciente, profissional,
  recepção, admin) e dashboards com indicadores.
- **Acessibilidade**: foco visível, modais com foco aprisionado, menu mobile com
  `aria-expanded`, contraste ≥ 4,5:1, skip-link e `prefers-reduced-motion`.
- **Polimento final (commit `0e737d7`)**: cards de horários reestruturados, grade
  responsiva sem overflow horizontal (validação por CDP em 1920/1366/768/390/360 px),
  experiência mobile (2 colunas de horários ≤ 430 px, modais em folha inferior), botão
  de perigo, tabelas com hover, cabeçalho sticky e refinamento dos dois temas.

## 6. Arquitetura

Monolito bem delimitado em dois processos: uma **API FastAPI** (que também serve o build
do React em produção) e o **SPA React**. Cada módulo de negócio é um pacote independente
com `models` / `schemas` / `service` / `router`, registrado em
[`app/main.py`](src/backend/app/main.py); no frontend, cada funcionalidade vive em
[`src/features/`](src/frontend/src/features/).

```mermaid
flowchart LR
    subgraph Navegador
        SPA["React SPA (Vite)<br/>src/frontend/src/features/*"]
    end
    subgraph API["Backend FastAPI (Python 3.12)"]
        R["Routers por módulo<br/>(auth, agendamento, faturamento, estoque, integracoes, ...)"]
        S["Services (regras de negócio)<br/>+ auditoria na mesma transação"]
        V1["API externa versionada<br/>/api/v1/integracoes (tokens + escopos)"]
    end
    subgraph Tarefas["Processos em segundo plano"]
        LEM["python -m app.lembretes<br/>(cron no Render)"]
        W["python -m app.integracoes.worker<br/>(outbox + webhooks + automações)"]
    end
    DB[("PostgreSQL 16<br/>SQLAlchemy 2 + Alembic")]
    EXT["Sistemas externos<br/>(webhooks HMAC-SHA256)"]
    SPA -->|"JSON + JWT"| R
    R --> S --> DB
    V1 --> EXT
    W --> DB
    W --> EXT
    LEM --> DB
```

Padrões transversais: relógio controlável nos testes, datas em UTC no banco exibidas em
`America/Sao_Paulo`, dinheiro em centavos (inteiro), textos de interface e erros em
português, paginação uniforme e tratamento central de erros de domínio.

## 7. Tecnologias utilizadas

| Camada | Tecnologia | Versão (fixada no projeto) |
|---|---|---|
| Backend | Python | 3.12 (Dockerfile e CI) |
| Backend | FastAPI | 0.115.6 |
| Backend | SQLAlchemy (ORM) | 2.0.36 |
| Backend | Alembic (migrations) | 1.14.0 |
| Backend | Pydantic Settings | 2.7.1 |
| Backend | PyJWT / bcrypt | 2.10.1 / 4.2.1 |
| Backend | psycopg (PostgreSQL) | 3.2.3 |
| Backend | ReportLab (PDF) | 4.2.5 |
| Frontend | React | 18.3.1 |
| Frontend | TypeScript | 5.9.3 |
| Frontend | Vite | 6.4.4 |
| Frontend | React Router | 6.30.6 |
| Frontend | TanStack Query | 5.104.1 |
| Banco de dados | PostgreSQL | 16 (docker-compose e CI) |
| Testes backend | pytest / httpx / pgserver (PostgreSQL embutido) | 8.3.4 / 0.28.1 / 0.1.4 |
| Testes frontend | Vitest + Testing Library | 3.2.7 / 10–16 |
| Infraestrutura | Docker (multi-stage), Render (web + cron), GitHub Actions | — |
| Ferramenta | cloc (contagem de linhas) | 2.10 |

## 8. Estrutura do projeto

```
├── SPEC/                    # 36 specs datadas (uma por parte, commitadas antes do código)
├── PLAN/ · TASKS/           # planos e listas de tarefas datados
├── src/
│   ├── backend/
│   │   ├── app/             # pacote FastAPI: app/<modulo>/{models,schemas,service,router}.py
│   │   │   ├── dados/       # seed idempotente com dados de demonstração (JSON)
│   │   │   └── main.py      # registro de todos os routers
│   │   ├── alembic/         # 21 migrations versionadas
│   │   └── start.sh         # entrada do container (migra + seed opcional + uvicorn)
│   └── frontend/
│       ├── src/
│       │   ├── features/    # uma pasta por funcionalidade (agendamento, estoque, ...)
│       │   ├── shared/      # Layout e componentes compartilhados
│       │   └── estilos.css  # design system (tokens, temas claro/escuro)
│       └── index.html
├── tests/
│   ├── backend/             # pytest (668 funções de teste, sem contar parametrizações)
│   ├── frontend/            # Vitest + Testing Library
│   └── mcp/                 # testes do servidor MCP
├── mcp/                     # servidor MCP do MarcaConsulta (agendamento via agente)
├── prompts/sessoes/         # exportação das sessões de planejamento
├── docs/                    # relatórios de apoio (evolução do código)
├── .github/workflows/ci.yml # CI: pytest, testes MCP, vitest e build
├── Dockerfile · render.yaml # container multi-stage e blueprint do Render
└── .mcp.json · .env.example
```

## 9. Banco de dados e migrations

PostgreSQL gerenciado por SQLAlchemy 2 com migrations Alembic (21 revisões versionadas
em [`src/backend/alembic/versions/`](src/backend/alembic/versions/)). Regras mantidas no
projeto:

- Datas e horas em **UTC** no banco, exibidas em `America/Sao_Paulo`.
- Dinheiro em **centavos (inteiro)**.
- Restrições de integridade no banco (índices únicos, `CHECK`, FKs) como última linha de
  defesa — ex.: índice único anti-duplicação de horário e `CHECK` de faixas de estoque.
- Seed idempotente com dados de demonstração (`python -m app.seed`, `SEED_DEMO=true`):
  usuários de demonstração, unidades, especialidades, profissionais e feriados.
- A suíte de testes valida upgrade, downgrade, re-upgrade e instalação do zero das
  migrations.

## 10. Instalação e execução

Pré-requisitos: Python 3.12, Node.js 20+ e Docker (para o PostgreSQL).

```bash
# 1. Configuração
cp .env.example .env                  # preencha os valores (seção 11)

# 2. Banco de dados (PostgreSQL 16)
docker compose up -d db

# 3. Backend
cd src/backend
pip install -r requirements.txt
alembic upgrade head                  # aplica as 21 migrations
python -m app.seed                    # dados de demonstração (idempotente)
uvicorn app.main:app --reload         # API em http://localhost:8000

# 4. Frontend (outro terminal)
cd src/frontend
npm install
npm run dev                           # http://localhost:5173
```

Processos em segundo plano (opcionais, dependem do banco e das migrations):

```bash
python -m app.lembretes              # lembra o paciente da consulta (cron no Render)
python -m app.integracoes.worker     # outbox, entregas de webhook e automações
```

**Usuários de demonstração** (senha `demo1234`):

| Perfil | E-mail |
|---|---|
| Paciente | paciente@demo.com |
| Profissional | medico@demo.com |
| Recepção | recepcao@demo.com |
| Administrador | admin@demo.com |

## 11. Variáveis de ambiente

Conforme [`.env.example`](.env.example) (nunca commitar `.env`):

| Variável | Uso |
|---|---|
| `DATABASE_URL` | Conexão PostgreSQL (SQLAlchemy) |
| `JWT_SECRET` | Assinatura dos tokens JWT (obrigatório, valor forte) |
| `APP_TIMEZONE` | Fuso de exibição (`America/Sao_Paulo`) |
| `VITE_APP_TIMEZONE` | Mesmo fuso exposto ao frontend (build) |
| `FRONTEND_URL` | Origem do frontend (CORS) |
| `TEST_DATABASE_URL` | Banco dos testes; sem ela, os testes sobem um PostgreSQL embutido (`pgserver`) |
| `SEED_DEMO` | `true` cria os dados de demonstração ao iniciar (idempotente) |
| `GIT_COMMIT` | Versão exibida em `/api/health` (no Render vem de `RENDER_GIT_COMMIT`) |
| `MARCACONSULTA_API_URL`, `MARCACONSULTA_EMAIL`, `MARCACONSULTA_SENHA` | Credenciais do servidor MCP (login do paciente de demonstração) |

## 12. Testes

Resultados **medidos em 30/11/2026** no commit `0e737d7`:

| Comando | Onde | Resultado |
|---|---|---|
| `python -m pytest` (suíte completa) | raiz | Interrompida aos ~70% por pressão de memória da máquina (sem nenhuma falha até a interrupção); última execução completa validada: **647 testes, exit 0** (30/11, validação do módulo de estoque, antes das partes de faturamento e integrações) |
| `npm test` (Vitest) | `src/frontend` | 35 arquivos, **346 testes, todos passando** |
| `npx tsc -b` | `src/frontend` | sem erros de tipo |
| `npm run build` | `src/frontend` | sucesso (aviso preexistente de chunk > 500 kB) |

Notas: a suíte do backend usa PostgreSQL embutido (`pgserver`) quando
`TEST_DATABASE_URL` não está definida, e leva cerca de 45–50 minutos porque cada teste
faz `TRUNCATE` de todas as tabelas para isolamento. O CI executa as três suítes a cada
push ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

## 13. Demonstração e imagens

Captura de referência do estado atual do sistema (30/11/2026, tema escuro):

![Captura de referência do MarcaConsulta (tema escuro)](captura_de_tela_de_referencia.png)

Não há outras imagens versionadas no repositório.

## 14. Deploy e execução em produção

O blueprint [`render.yaml`](render.yaml) configura exatamente três recursos:

1. **Web service** `marcaconsulta` (Docker, plano gratuito, health check em
   `/api/health`) — o container roda migrações, seed opcional e uvicorn servindo a API
   e o build do React (multi-stage no [`Dockerfile`](Dockerfile)).
2. **Cron job** `lembretes-consulta` (`*/15 * * * *`, `python -m app.lembretes`).
3. **PostgreSQL gerenciado** `marcaconsulta-db`.

O deploy foi validado em produção na AP1 (commit `c252ad6`). **Não há evidência de
deploy atualizado recente**: em 30/11/2026 o health check da instância pública não
respondeu em 60 s (instância gratuita hiberna após inatividade). O worker de integrações
(`python -m app.integracoes.worker`) é executável localmente mas **não** está declarado
no blueprint do Render — seria preciso adicionar um serviço para tê-lo rodando em
produção.

## 15. Segurança e privacidade

Mecanismos presentes no código (sem pretensão de auditoria formal de conformidade):

- Autenticação JWT com renovação, logout e bloqueio por tentativas; senhas com bcrypt.
- Autorização por perfil em toda a API; isolamento de dados por unidade/clínica nas
  consultas administrativas, na recepção e nos relatórios.
- Concorrência protegida: `SELECT ... FOR UPDATE` na marcação de horários, nas
  transições de atendimento e no outbox.
- Trilha de auditoria imutável cobrindo pagamentos, agendamentos, atendimento,
  prontuário, faturamento, estoque e integrações.
- Integrações: tokens de API com hash SHA-256 (segredo exibido só na criação), escopos,
  expiração e revogação; webhooks com HMAC-SHA256 + timestamp anti-replay; proteção
  contra SSRF (bloqueio de loopback, redes privadas, link-local e metadados de nuvem);
  automações sem execução de código arbitrário e com proteção contra ciclos.
- Nenhum segredo no código ou no git: configuração exclusivamente por variáveis de
  ambiente (`.env` no `.gitignore`); o CI e o projeto checam a ausência de segredos nas
  sessões exportadas.
- Privacidade (contexto LGPD/saúde): aceite eletrônico de termos de consentimento,
  minimização de dados expostos pela API externa (endpoints sensíveis protegidos por
  escopos), auditoria de acesso ao prontuário e retenção limitada documentada nas specs.
  A conformidade legal integral exige auditoria própria — o projeto não a declara.

## 16. Evolução desde o fork

O projeto original (AP1) entregou o MVP completo: cadastro e login, clínicas e
profissionais, agenda e disponibilidade, busca, agendamento, publicação (Docker, Render,
CI) e servidor MCP — 39 commits até `a0aa3bb` (20/10/2026).

A partir do fork, o MarcaConsulta (AP2) adicionou **92 commits** (11/11 a 30/11/2026),
em ordem cronológica:

| Período | Parte | Entregas principais |
|---|---|---|
| 11–12/11 | Exportação para calendário | iCal das consultas do paciente |
| 13/11 | Notificações internas | Modelo, templates, endpoints, sino com contador |
| 13/11 | Check-in e atendimento | Transições concorrentes, fila do dia, comprovante PDF |
| 15/11 | Avaliações e reputação | Nota e total reais no perfil e na busca |
| 17/11 | Lista de espera inteligente | Conversão automática quando abre horário |
| 27/11 | Landing + design system | Tokens, tipografia, hero, busca pública, acessibilidade |
| 27/11 | Relatórios de gestão | Indicadores para admin e recepção |
| 28/11 | Painel do profissional | Indicadores, evolução diária, avaliações |
| 28/11 | Convênios e pagamentos (MVP) | Planos, carteirinhas, caixa do dia, Pix simulado |
| 28/11 | Trilha de auditoria | Registro imutável com filtros por unidade |
| 28/11 | Relatórios financeiros + repasses | Receitas, estornos, comissões |
| 28/11 | Lembretes e confirmação | Cron no Render, confirmação da consulta |
| 28/11 | Salas e recursos + painel de chamadas | Gestão de salas; TV de chamadas da recepção |
| 29/11 | Horários por dia + calendário | Seleção por data com visão mensal |
| 29/11 | Prontuário eletrônico (PEP MVP) | Histórico, anotação sob visibilidade, auditoria |
| 29/11 | Anamnese + documentos/exames | Questionário pré-consulta; anexos do atendimento |
| 29/11 | Temas claro/escuro | Alternância persistente por tokens |
| 29/11 | Termos e aceite eletrônico | Versões de termos e histórico de aceites |
| 29–30/11 | Agendamentos recorrentes | Séries, ocorrências, conflitos, histórico |
| 30/11 | Estoque, compras e insumos | Rastreabilidade, lotes, FEFO, inventário, kits |
| 30/11 | Faturamento TISS | Guias, lotes, glosas, recursos, conciliação (motor XML planejado, não commitado) |
| 30/11 | Central de Integrações | API v1, tokens, outbox, webhooks, automações, worker |
| 30/11 | Polimento visual (`0e737d7`) | Grade de horários sem overflow, mobile, temas |

## 17. Comparação quantitativa

Medição reproduzível com **cloc 2.10**, nos commits `a0aa3bb` (original) e `0e737d7`
(atual), com critérios idênticos. Metodologia completa em
[`docs/RELATORIO-EVOLUCAO-CODIGO.md`](docs/RELATORIO-EVOLUCAO-CODIGO.md).

| Indicador | Projeto original | MarcaConsulta atual | Diferença | Crescimento |
|---|---:|---:|---:|---:|
| Linhas de código (produção + testes + scripts/config) | 6.849 | 54.872 | +48.023 | **+701,2%** |
| Arquivos de código | 112 | 358 | +246 | +219,6% |
| Backend (produção) | 2.543 | 19.948 | +17.405 | +684,4% |
| Frontend (produção) | 2.062 | 18.925 | +16.863 | +817,8% |
| Testes | 1.660 | 15.400 | +13.740 | +827,7% |
| Documentação | 920 | 6.260 | +5.340 | +580,4% |
| **Total geral** | **7.769** | **61.132** | **+53.363** | **+686,9%** |

Distribuição por linguagem no estado atual (linhas de código):

| Linguagem | Arquivos | Linhas |
|---|---:|---:|
| Python | 176 | 28.366 |
| TypeScript | 161 | 23.785 |
| Markdown (documentação) | 60 | 6.260 |
| CSS | 1 | 1.950 |
| JSON (seed e configuração) | 7 | 520 |
| YAML / Text / INI / HTML / Mako / Dockerfile / Shell | 13 | 251 |

O crescimento não é apenas volume: cada parte nova adicionou regras de negócio com
testes, migrations, endpoints, telas e documentação — 28 módulos de backend, 24
features de frontend, 21 migrations e 15.400 linhas de testes (eram 1.660).
Sob o critério de contagem do enunciado (cloc sem Markdown/JSON/YAML/prompts), os
números são 6.194 → **54.200** linhas (+775,0%).

## 18. Limitações e funcionalidades futuras

Limitações reais do estado atual (não implementado ou fora de escopo por spec):

- **Meta de 100 mil linhas do enunciado não atingida**: 61.132 linhas medidas
  (54.200 sob o critério do enunciado) em 30/11/2026.
- Prontuário estruturado (CID, prescrição, evolução) e telemedicina — fora do escopo
  nas specs.
- Pagamentos **simulados** (sem gateway real) e sem integração real com operadoras de
  convênio.
- Motor TISS de geração/leitura/validação de XML: previsto no plano de faturamento,
  porém ausente do código commitado (o ciclo de guias/lotes/glosas opera sem arquivos
  XML).
- Aplicativo móvel nativo inexistente (a web é responsiva).
- Worker de integrações não configurado no Render; sem rate limiting por cliente na API
  de integrações; deploy atual não revalidado (instância gratuita hiberna).
- Sessões de prompts da AP2 não exportadas para `prompts/sessoes/` (apenas a sessão
  inicial da AP1 está versionada).
- Suíte completa do backend leva ~45–50 min por causa do `TRUNCATE` por teste.

Candidatos naturais para evolução, já registrados nas specs como fora de escopo:
prontuário completo, gateway de pagamento real, operadora real, worker no blueprint,
rate limiting e exportação das sessões.

## 19. Créditos e origem

**Projeto original (AP1)** — [`LeidySts/dsai-ap1-consultas`](https://github.com/LeidySts/dsai-ap1-consultas):

| Nome | GitHub |
|---|---|
| Leidiane Santos dos Santos | [@LeidySts](https://github.com/LeidySts) |
| Dídimo Luan | [@DLuanNeves](https://github.com/DLuanNeves) |

**Evolução (AP2)** — este repositório ([`williansf90/dsai-ap2-consultas`](https://github.com/williansf90/dsai-ap2-consultas)):
92 commits assinados por Willian Felicidade, de 11/11/2026 a 30/11/2026. O histórico do
projeto original foi preservado integralmente (sem squash, rebase ou reescrita).

**Ferramentas e modelos de IA** (conforme os trailers dos commits e o registro das
sessões): Claude (claude.ai) com Claude Opus 5.5 (leitura da atividade e specs
iniciais); Claude Code com claude-opus-5-5 (implementação da maior parte das partes);
claude/deepseek-v4-pro (landing, design system e modernização visual); além de edições
manuais (`+ manual` nos trailers).

## 20. Licença

Nenhum arquivo de licença existe no repositório original nem neste repositório. Na
ausência de licença declarada, os direitos autorais do código permanecem com os
respectivos autores e não há concessão explícita de uso a terceiros.
