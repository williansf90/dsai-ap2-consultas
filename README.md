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

Linha de base de **28/11/2026** (cloc 2.10), sobre os 252 arquivos rastreados do Git
(working tree limpo na data da medição — sem arquivos modificados ou não rastreados).

Comando:
```bash
cloc . --vcs=git \
  --exclude-dir=node_modules,dist,build,.venv,venv,__pycache__,.pytest_cache,.mypy_cache,.ruff_cache,coverage,.git \
  --not-match-f='(lock|\.min\.|tsbuildinfo)' \
  --force-lang="Text,example"
```

Exclusões e critérios:
- Fora da contagem: dependências e artefatos gerados (`node_modules`, `dist`, `build`,
  `.venv`, caches de pytest/mypy/ruff, `package-lock.json`, `tsconfig.tsbuildinfo`),
  binários (favicons em `src/frontend/public/`) e `__init__.py` vazios.
- `.env` e `.env.bak` ficam de fora por serem ignorados pelo `.gitignore` (segredos locais).
- `.gitignore`, `.dockerignore` e `.gitattributes` não são classificados pelo cloc; foram
  somados à mão na linha `Text` abaixo (45 linhas).

### Total por linguagem
```
-------------------------------------------------------------------------------
Language                     files          blank        comment           code
-------------------------------------------------------------------------------
TypeScript                      78            535             87           7484
Python                          87           1996            441           7451
Markdown                        38            556              0           2406
CSS                              1             50             61           1349
JSON                             7              0              0            520
YAML                             3              5              0            104
Text                             7              5              0             72
INI                              2              8              0             31
HTML                             1              0              0             21
Mako                             1              6              0             16
Dockerfile                       1              1              2             15
Bourne Shell                     1              0              1              7
-------------------------------------------------------------------------------
SUM:                           227           3162            592          19476
-------------------------------------------------------------------------------
```

### Por categoria
| Categoria | Arquivos | Linhas de código |
|---|---:|---:|
| Backend (`src/backend/` — app + Alembic) | 68 | 4.596 |
| Frontend (`src/frontend/src/` + `index.html`) | 61 | 6.252 |
| Testes backend (`tests/backend/` + `tests/mcp/`) | 24 | 3.027 |
| Testes frontend (`tests/frontend/`) | 18 | 2.571 |
| Scripts e configurações | 17 | 499 |
| Documentação (`README`, `SPEC/`, `PLAN/`, `TASKS/`, `prompts/`, `loop/`) | 39 | 2.531 |
| **Total** | **227** | **19.476** |

> Contagem anterior (06/10/2026, fase MVP, commit `b272e50`): 157 arquivos e 15.072 linhas,
> excluindo Markdown/JSON/YAML e a pasta `prompts/`. Substituída por esta linha de base.
