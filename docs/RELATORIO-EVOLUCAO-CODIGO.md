# Relatório de Evolução do Código — MarcaConsulta

**Data da medição:** 2026-11-30
**Ferramenta:** cloc v2.10 (AlDanial/cloc, instalado via WinGet)

Este documento detalha a metodologia e os números da comparação quantitativa entre o
projeto original e o MarcaConsulta atual, resumida no [`README.md`](../README.md).

---

## 1. Referências de medição

| Item | Valor |
|---|---|
| Repositório original (AP1) | <https://github.com/LeidySts/dsai-ap1-consultas> (remote `upstream`) |
| Repositório atual (AP2) | <https://github.com/williansf90/dsai-ap2-consultas> (remote `origin`) |
| **Commit-base do fork** | `a0aa3bbf4e2544b386fbc861fa7ae92860b56134` — `loop:registro da volta 1(parou)`, 2026-10-20 |
| **Commit atual medido** | `0e737d7` — `style(ui): polish visual identity and responsive layouts`, 2026-11-30 |
| Commits no histórico | 131 no total; 39 herdados do projeto original + **92 do MarcaConsulta (AP2)** |
| Período da evolução | 2026-11-11 a 2026-11-30 |

O `merge-base` entre `main` e `upstream/main` é exatamente `a0aa3bb`, que também é o
HEAD do repositório original — ou seja, o projeto original **não recebeu commits depois
do fork**, e `a0aa3bb` representa com precisão o código existente antes das modificações
do MarcaConsulta. O histórico não foi reescrito: os 39 commits originais permanecem
ancestrais do branch atual.

## 2. Metodologia de contagem

As duas medições usam **exatamente os mesmos critérios**:

1. A árvore de cada commit foi extraída com `git archive` para diretórios temporários
   (nada do working tree, nada de arquivos não rastreados).
2. O cloc foi executado em cada árvore com o mesmo comando:

```bash
cloc <diretorio> \
  --exclude-dir=node_modules,dist,build,.venv,venv,__pycache__,.pytest_cache,.mypy_cache,.ruff_cache,coverage,.git \
  --not-match-f='(lock|\.min\.|tsbuildinfo)' \
  --force-lang="Text,example"
```

**Excluídos da contagem:** dependências e artefatos gerados (`node_modules`, `dist`,
`build`, `.venv`, caches de pytest/mypy/ruff, `coverage`, `.git`), arquivos de lock
(`package-lock.json`), arquivos minificados e `tsconfig.tsbuildinfo` (artefato do `tsc -b`).

**Incluídos:** todo o restante da árvore do commit — código de produção, testes,
migrations, dados de seed (JSON), scripts, configuração e documentação (Markdown).

**Critérios:**

- Linhas contadas: **linhas físicas de código** (cloc exclui linhas em branco e
  comentários); arquivos vazios (ex.: `__init__.py`) entram no total de arquivos com
  zero linhas.
- Linguagens detectadas pelo cloc: Python, TypeScript (`.ts`/`.tsx`), CSS, HTML, JSON,
  Markdown, YAML, Text (`.env.example`, `.gitignore`, `.dockerignore`, `.gitattributes`),
  INI (`pytest.ini`, `alembic.ini`), Mako, Dockerfile e Bourne Shell (`start.sh`).
- Nenhum arquivo `.sql` no repositório (as migrations são escritas em Python, via Alembic).

**Categorias** (idênticas nos dois commits):

| Categoria | Critério |
|---|---|
| Backend (produção) | `src/backend/**` (pacote `app` + Alembic + `start.sh`) |
| Frontend (produção) | `src/frontend/src/**` + `src/frontend/index.html` |
| Testes backend | `tests/backend/**` + `tests/mcp/**` |
| Testes frontend | `tests/frontend/**` |
| Scripts e configuração | demais arquivos não-Markdown (`package.json`, `render.yaml`, `Dockerfile`, CI, `mcp/servidor.py`, `.env.example`, `.gitignore`, `.mcp.json` etc.) |
| Documentação | arquivos `.md` (README, `SPEC/`, `PLAN/`, `TASKS/`, `prompts/`, `loop/`) |

## 3. Medição do commit-base do fork (`a0aa3bb`)

### Por linguagem

| Linguagem | Arquivos | Linhas de código |
|---|---:|---:|
| Python | 51 | 3.487 |
| TypeScript | 40 | 2.565 |
| Markdown | 21 | 920 |
| JSON | 7 | 520 |
| YAML | 3 | 104 |
| CSS | 1 | 61 |
| INI | 2 | 31 |
| Text | 4 | 31 |
| Mako | 1 | 16 |
| Dockerfile | 1 | 15 |
| HTML | 1 | 12 |
| Bourne Shell | 1 | 7 |
| **Total** | **133** | **7.769** |

### Por categoria

| Categoria | Arquivos | Linhas |
|---|---:|---:|
| Backend (produção) | 40 | 2.543 |
| Frontend (produção) | 31 | 2.062 |
| Testes backend (incl. MCP) | 16 | 1.115 |
| Testes frontend | 10 | 545 |
| Scripts e configuração | 15 | 584 |
| Documentação | 21 | 920 |
| **Total** | **133** | **7.769** |

## 4. Medição do MarcaConsulta atual (`0e737d7`)

### Por linguagem

| Linguagem | Arquivos | Linhas de código |
|---|---:|---:|
| Python | 176 | 28.366 |
| TypeScript | 161 | 23.785 |
| Markdown | 60 | 6.260 |
| CSS | 1 | 1.950 |
| JSON | 7 | 520 |
| YAML | 3 | 117 |
| Text | 4 | 35 |
| INI | 2 | 31 |
| HTML | 1 | 30 |
| Mako | 1 | 16 |
| Dockerfile | 1 | 15 |
| Bourne Shell | 1 | 7 |
| **Total** | **418** | **61.132** |

### Por categoria

| Categoria | Arquivos | Linhas |
|---|---:|---:|
| Backend (produção) | 142 | 19.948 |
| Frontend (produção) | 125 | 18.925 |
| Testes backend (incl. MCP) | 39 | 8.591 |
| Testes frontend | 37 | 6.809 |
| Scripts e configuração | 15 | 599 |
| Documentação | 60 | 6.260 |
| **Total** | **418** | **61.132** |

## 5. Comparação

| Indicador | Original (`a0aa3bb`) | Atual (`0e737d7`) | Diferença | Crescimento |
|---|---:|---:|---:|---:|
| Linhas de código (produção + testes + scripts/config) | 6.849 | 54.872 | +48.023 | **+701,2%** |
| Arquivos de código | 112 | 358 | +246 | +219,6% |
| Backend (produção) | 2.543 | 19.948 | +17.405 | +684,4% |
| Frontend (produção) | 2.062 | 18.925 | +16.863 | +817,8% |
| Testes | 1.660 | 15.400 | +13.740 | +827,7% |
| Documentação | 920 | 6.260 | +5.340 | +580,4% |
| **Total geral** | **7.769** | **61.132** | **+53.363** | **+686,9%** |

O crescimento percentual usa a fórmula (linhas atuais − linhas originais) ÷ linhas originais × 100.

## 6. Critério de contagem do enunciado (cloc sem Markdown/JSON/YAML/prompts)

O enunciado da atividade indicava o cloc com exclusão de Markdown, JSON, YAML, CSV,
Text, SVG e da pasta `prompts/`. Sob esse critério, as mesmas árvores resultam em:

| Indicador | Original | Atual |
|---|---:|---:|
| Arquivos | 98 | 344 |
| Linhas | 6.194 | 54.200 |
| Crescimento | — | **+775,0%** |

## 7. Limitações da medição

1. **Metodologia antiga diferente.** O README original (commit `b272e50`) registrou
   5.209 linhas com critérios distintos (excluía `prompts/`, Markdown/JSON/YAML e usava
   `--vcs=git`). Esse número não é diretamente comparável com esta medição; a comparação
   acima foi refeita com critério único nos dois commits.
2. **Arquivos não rastreados.** O working tree contém 7 arquivos de documentação ainda
   não commitados (planos e tarefas de trilha de auditoria e faturamento, e três
   relatórios finais; ~571 linhas físicas). Por estarem fora do commit medido, não entram
   na contagem.
3. **Linhas como proxy imperfeito.** Linhas de código indicam volume de trabalho, não
   qualidade; a comparação qualitativa está no README, seção "Evolução desde o fork".
4. **Contagens anteriores.** O número de 58.316 linhas citado durante o desenvolvimento
   (metodologia não registrada) foi substituído por esta medição; o baseline de
   28/11/2026 (19.476 linhas, commit `b9f4824`) usava a mesma ferramenta e critérios
   desta medição e permanece válido como marco intermediário.
