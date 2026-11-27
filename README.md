# MarcaConsulta

Aplicação web para marcação de consultas em clínicas, construída com um agente de IA seguindo
Spec-Driven Development (spec → plan → tasks). Atividade Prática 1 de Desenvolvimento de Software
Apoiado por IA (UFPA, 2026.4, Prof. Gustavo Pinto).

## 🔗 Aplicação publicada
**URL:** <https://marcaconsulta.onrender.com>

> Se o serviço estiver "dormindo" (plano gratuito), o primeiro acesso pode levar até 1 minuto.

### Usuários de demonstração
| Perfil | E-mail | Senha |
|---|---|---|
| Paciente | paciente@demo.com | demo1234 |
| Profissional | medico@demo.com | demo1234 |
| Recepção | recepcao@demo.com | demo1234 |
| Administrador | admin@demo.com | demo1234 |

## 👥 Dupla
| Nome | GitHub |
|---|---|
| LEIDIANE SANTOS DOS SANTOS | @LeidySts |
| DIDIMO LUAN | @DLuanNeves |

## 🧱 Stack
- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, pytest
- **Frontend:** React 18, TypeScript, Vite, React Router, TanStack Query, Vitest
- **Publicação:** Docker no Render (`render.yaml`) + PostgreSQL gerenciado do Render

## ✨ Experiência

O MarcaConsulta adota identidade visual **healthtech premium** (navy `#0B2545` + teal `#0F766E`,
fonte Inter, design system em CSS puro com tokens — `src/frontend/src/estilos.css`) e uma
**Landing Page pública** na rota `/`:

- **Busca pública** de profissionais por especialidade, unidade, nome e data — sem login.
- **Especialidades e profissionais reais** com foto (ou iniciais), nota média e total de avaliações.
- **Horários livres reais** por profissional, tipo de consulta e unidade, exibidos em America/Sao_Paulo.
- **Agendamento com cadastro**: o visitante escolhe o horário, cria a conta (ou entra) e volta à
  confirmação com a seleção preservada na URL (`/agendar/confirmar?...`), sempre revalidada pelo backend.
- **Áreas autenticadas** modernizadas: paciente (consultas, remarcação, notificações, lista de espera,
  oportunidades, avaliações), profissional (agenda, disponibilidade, avaliações), recepção (fila,
  agendamento em etapas, painel da espera, vínculos) e administração (unidades, especialidades,
  profissionais, feriados).
- **Acessibilidade**: foco visível, modais com foco aprisionado, menu mobile com `aria-expanded`,
  contraste ≥ 4,5:1, skip-link, `prefers-reduced-motion` e modo escuro por tokens.

Documentação da parte: [`SPEC/2026-11-27-landing-e-modernizacao.md`](SPEC/2026-11-27-landing-e-modernizacao.md).

## ▶️ Como rodar localmente
```bash
cp .env.example .env              # preencha os valores
docker compose up -d db           # sobe o PostgreSQL
cd src/backend && pip install -r requirements.txt
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload     # API em http://localhost:8000
cd ../frontend && npm install && npm run dev   # front em http://localhost:5173
```
Testes: `pip install -r src/backend/requirements-dev.txt`, depois `pytest` (backend) e `npm test` (frontend), na raiz.
Sem `TEST_DATABASE_URL`, os testes do backend sobem um PostgreSQL embutido (`pgserver`).

## 📐 Specs
Uma spec por parte do sistema, datada, em [`SPEC/`](SPEC/). Comece por
[`SPEC/2026-09-30-visao-geral.md`](SPEC/2026-09-30-visao-geral.md).

## 🤖 Ferramentas e modelos usados
| Ferramenta | Modelo | Usada para |
|---|---|---|
| Claude (claude.ai) | Claude Opus 5.5 | Leitura da atividade, rascunho das specs, README e AGENTS.md |
| Claude Code | claude-opus-5-5 | Plano, tarefas, implementação, testes e deploy (MVP) |
| Claude Code | deepseek-v4-pro | Landing Page, design system e modernização visual |

Todas as sessões, do primeiro ao último prompt, estão em [`prompts/sessoes/`](prompts/sessoes/)
(exportações brutas, nome `AAAA-MM-DD-HHMM-<ferramenta>.<ext>`).

## 📊 Números
| | |
|---|---|
| Specs | 17 (+ 2 planos e 2 listas de tarefas datados) |
| Sessões | PREENCHER |
| Prompts | PREENCHER |
| Horas | PREENCHER |

## 📏 Contagem de linhas (cloc)
Comando:
```bash
cloc . --vcs=git \
  --exclude-dir=node_modules,vendor,dist,build,prompts \
  --exclude-lang=Markdown,JSON,YAML,CSV,Text,SVG \
  --not-match-f='(lock|\.min\.)'
```

### Total
```
-------------------------------------------------------------------------------
Language                     files          blank        comment           code
-------------------------------------------------------------------------------
Python                          79           1845            380           6879
TypeScript                      71            485             75           6851
CSS                              1             49             56           1255
INI                              2              8              0             31
HTML                             1              0              0             18
Mako                             1              6              0             16
Dockerfile                       1              1              2             15
Bourne Shell                     1              0              1              7
-------------------------------------------------------------------------------
SUM:                           157           2394            514          15072
-------------------------------------------------------------------------------
```

### Só testes
```
-------------------------------------------------------------------------------
Language                     files          blank        comment           code
-------------------------------------------------------------------------------
Python                          22            844            101           2779
TypeScript                      16            228             21           2368
-------------------------------------------------------------------------------
SUM:                            38           1072            122           5147
-------------------------------------------------------------------------------
```

### Sem testes
```
-------------------------------------------------------------------------------
Language                     files          blank        comment           code
-------------------------------------------------------------------------------
TypeScript                      55            257             54           4483
Python                          57           1001            279           4100
CSS                              1             49             56           1255
INI                              2              8              0             31
HTML                             1              0              0             18
Mako                             1              6              0             16
Dockerfile                       1              1              2             15
Bourne Shell                     1              0              1              7
-------------------------------------------------------------------------------
SUM:                           119           1322            392           9925
-------------------------------------------------------------------------------
```
