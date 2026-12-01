# Tarefas — Polimento visual do MarcaConsulta (2026-11-30)

## Prioridade 1 — Horários disponíveis

- [x] Cards de horário: horário em destaque (1ª linha) + unidade em tipografia
      secundária (2ª linha), conteúdo centralizado e vertical (`SeletorHorarios.tsx`).
- [x] Grade `auto-fill minmax(...)`: desktop múltiplas colunas, tablet 3–4,
      celular 2 colunas; sem overflow horizontal.
- [x] Estados: disponível (borda discreta), hover, selecionado (teal preenchido),
      foco visível; carregamento e vazio já existentes mantidos.
- [x] Faixa de dias: alinhamento, destaque do selecionado, contagem, setas
      circulares e "Escolher outra data" refinados; deslize no celular preservado.
- [x] Testes de `SeletorHorarios` continuam passando (346/346).

## Prioridade 2 — Identidade global (estilos.css)

- [x] Tokens: `--mc-teal-hover`, `--mc-anel-foco` nos dois temas; hovers explícitos.
- [x] Tipografia: pesos 700/600 em títulos, `marca` com ponto teal, labels 500.
- [x] Botões: hover/foco/ativo/desabilitado explícitos (sem `filter`);
      `.destructivo` (perigo) com identidade própria; setas circulares.
- [x] Formulários: altura padrão de 40 px, anel de foco teal, erro/desabilitado,
      placeholders, `accent-color` em checkbox/radio, coluna `minmax(0,1fr)`
      em labels (selects não estouram), reset de `fieldset`.
- [x] Cards/superfícies: padding 20 px, indicadores com barra teal e valores 1.875rem.
- [x] Tabelas: células 10/12 px, hover de linha, última linha sem borda.
- [x] Navegação: `.topo` sticky com sombra, página atual indicada (NavLink +
      `.ativo`), hovers em pílula.
- [x] Modais: folha inferior no celular (raio 16 px, safe-area); alertas com
      tint sutil por tipo; estado vazio com borda tracejada.
- [x] Blocos de código/tokens (integrações) e listas `.modulos` estilizados.

## Prioridade 3 — Telas de apresentação

- [x] Landing + cabeçalho público (hero com brilho teal, títulos 1.5rem,
      hovers com elevação nos cards de passos/especialidades/profissionais).
- [x] Login/Cadastro (herdam os componentes globais; verificados em 390 px).
- [x] Meu painel e Relatórios (indicadores com destaque, gráficos com hover).
- [x] Página do profissional (perfil + horários) e busca (verificadas em
      1366/768/390 px via screenshot).
- [x] Agenda, fila, caixa, repasses, prontuário (reset de listas, anotação em
      caixa), estoque (`.indicadores`/`.modulos`), integrações (`.destructivo`,
      `pre.json`, `code.token-puro`): consistência via componentes globais.

## Prioridade 4 — Validação

- [x] Tema claro e tema escuro (screenshots nos dois; contraste revisado).
- [x] Responsividade 1920/1366/768/390/360: medições CDP (colunas, larguras,
      scrollWidth) e screenshots — **zero overflow horizontal**.
- [x] `npm test` (Vitest): 35 arquivos, 346 testes passando.
- [x] `npm run build`: sem erros (aviso de chunk >500 kB é preexistente).
- [x] Relatório final e commit único conforme a spec.
