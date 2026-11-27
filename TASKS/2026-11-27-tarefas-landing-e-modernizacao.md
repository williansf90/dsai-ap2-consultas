# Tarefas — Landing Page e Modernização Visual (2026-11-27)

Plano: [`PLAN/2026-11-27-plano-landing-e-modernizacao.md`](../PLAN/2026-11-27-plano-landing-e-modernizacao.md)
Spec: [`SPEC/2026-11-27-landing-e-modernizacao.md`](../SPEC/2026-11-27-landing-e-modernizacao.md)

Como usar:
- Executar **na ordem**, uma por vez. Marcar `[x]` ao terminar.
- "Pronto" = testes da tarefa passando + `pytest` e `npm test` verdes + commit.
- Commit: `<parte>: <o que mudou>` com os trailers `Agent: ...` e
  `Spec: SPEC/2026-11-27-landing-e-modernizacao.md`.
- Abreviatura: **LM** = `SPEC/2026-11-27-landing-e-modernizacao.md`.

---

## Fase 1 — Design system e identidade visual

- [x] **01. Tokens e camadas do CSS** — LM §Identidade visual, §Design system
  `estilos.css` reorganizado em camadas (tokens / base / componentes / utilitários); paleta
  navy/teal/neutros/semânticos; escala de 4 px; raios 8/12/999; sombras sm/md/lg; alturas 40/48;
  breakpoints 640/768/1024/1280; modo escuro por tokens; classes atuais como alias.
  Teste: suítes existentes verdes (visual conferido manualmente).
- [x] **02. Tipografia Inter** — LM §Identidade visual
  `index.html` (Google Fonts, `display=swap`, fallback `system-ui`); tokens de fonte e escala.
- [x] **03. Componente de ícones** — LM §Design system
  `shared/ui/Icone.tsx` (SVG inline, viewBox 24); substituir emojis/glifos de ação: Sino (🔔),
  setas da AgendaProfissional (←/→), estrelas (★/☆) em `Estrelas.tsx` e `AvaliacaoForm.tsx`.
  Teste: rótulos acessíveis (`aria-label`/`aria-hidden`) em novo `ui.test.tsx`.
- [x] **04. Classes padronizadas de componentes** — LM §Design system
  `.botao` (primário/secundário/terciário + estados hover/active/focus-visible/disabled/loading),
  `.campo`, `.badge`, `.alerta`, `.tabela`, `.spinner`.
- [x] **05. Modal acessível** — LM §Design system
  `shared/ui/Modal.tsx` (`role="dialog"`, foco aprisionado, Escape, backdrop, foco devolvido);
  substituir `window.confirm` em MinhasConsultas (cancelar), MinhasInscricoes (cancelar
  inscrição) e FilaDoDia (marcar falta).
  Testes: `modal.test.tsx` (foco, Escape, aria); suites agendamento/espera/atendimento ajustadas.
- [x] **06. Paginação, estado vazio e loading** — LM §Design system
  `shared/ui/{Paginacao,EstadoVazio,Spinner}.tsx`; substituir os 6 blocos de paginação
  (ResultadosBusca, MinhasAvaliacoes, CentralNotificacoes, Oportunidades, PainelEspera,
  ListaAdmin) e os padrões repetidos de vazio/loading.
  Teste: suítes existentes verdes.
- [ ] Commit: `design-system: tokens, tipografia, ícones, modal e paginação` (Spec: LM)

## Fase 2 — Header, navegação e estrutura da Landing Page

- [x] **07. Header e rodapé públicos** — LM §Landing Page
  `features/landing/PublicoLayout.tsx`: header sticky (marca; âncoras Início, Especialidades,
  Profissionais, Como funciona; Entrar; Criar conta; menu mobile com `aria-expanded` e gestão de
  foco); rodapé (marca, âncoras, acesso, nota de privacidade — sem contato fictício).
- [x] **08. Layout autenticado com a identidade nova** — LM §Design system
  `shared/Layout.tsx`: badge de perfil, menus por perfil preservados, Sair.
- [x] **09. Estrutura da Landing na rota `/`** — LM §Landing Page
  `features/landing/Landing.tsx` com as 8 seções (esqueleto navegável); `App.tsx`: `/` → Landing;
  conteúdo de `features/busca/Home.tsx` migra para o Hero (Fase 3) e a Home é removida; `/busca`
  permanece.
- [x] **10. Testes da estrutura** — LM critério 1
  `tests/frontend/landing.test.tsx` (renderiza sem login; âncoras; menu mobile);
  `home.test.tsx` substituído.
- [ ] Commit: `landing: estrutura, header e rodapé públicos` (Spec: LM)

## Fase 3 — Busca pública e apresentação de profissionais

- [x] **11. Hero com busca real** — LM §Landing Page
  Título e subtítulo exatos; reutiliza `FormularioBusca` (filtros → `/busca` na URL).
- [x] **12. Seção Especialidades** — LM §Landing Page
  `GET /api/publico/filtros` + `shared/especialidades.ts` (mapa nome → ícone, fallback genérico);
  clique → `/busca?especialidade_id=…`; estado vazio.
- [x] **13. Seção Profissionais** — LM §Landing Page
  Cards reais de `GET /api/publico/profissionais`: foto (fallback de iniciais), especialidades,
  nota média, total de avaliações, unidades, link `/profissionais/:id`; estado vazio.
- [x] **14. Backend aditivo: `total_avaliacoes`** — LM §Ajuste mínimo de contrato público
  `app/busca/schemas.py` + `app/busca/service.py` (valor já calculado em `reputacoes()`).
  Testes backend em `test_busca.py`: campo presente e correto; 0 sem avaliações; contrato antigo
  preservado.
- [x] **15. Visual novo de busca e perfil público** — LM §Modernização
  `features/busca/ResultadosBusca.tsx` e `features/clinicas/PaginaProfissional.tsx` com cards,
  foto/fallback, nota e total.
  Testes: `busca.test.tsx` estendido (total exibido; fallback de foto).
- [ ] Commit: `busca: landing com hero, especialidades e profissionais reais` (Spec: LM)

## Fase 4 — Consulta e seleção de horários

- [x] **16. Seção Horários disponíveis** — LM §Landing Page
  Seletor de profissional (ativos) + tipo de consulta + `SeletorHorarios` reutilizado.
- [x] **17. Refino visual do SeletorHorarios** — LM §Design system
  Chips de horário com estados claros; contrato inalterado (usado por perfil, remarcar e
  recepção).
- [x] **18. CTA "Agendar consulta"** — LM RN02
  Navega para `/agendar/confirmar?profissional=<id>&tipo=<id>&unidade=<id>&inicio=<ISO>` —
  montar a query com `URLSearchParams.set(...)` + `toString()` (o `+` de offsets positivos vira
  `%2B`); **nunca** concatenar o ISO diretamente na query string.
- [x] **19. Testes da seção** — LM critérios 5 e 6
  `landing.test.tsx`: seção carrega horários reais e navega com os 4 parâmetros; agrupamento por
  dia em America/Sao_Paulo (busca.test.tsx já cobre; manter verde).
- [ ] Commit: `landing: consulta e seleção de horários reais` (Spec: LM)

## Fase 5 — Cadastro, login e continuidade do agendamento

- [x] **20. RotaProtegida com destino configurável** — LM RN03, critério 7
  Prop de destino de redirect usada **somente** na rota `/agendar/confirmar` (→ `/cadastro`);
  todas as demais rotas protegidas mantêm o comportamento atual (`/login`); preserva
  `pathname + search` em `state.de`.
- [x] **21. Link inverso no cadastro** — LM RN04
  `Cadastro.tsx`: "Já tenho conta" → `/login` com o mesmo `state`; `Login.tsx` mantém a
  preservação atual.
- [x] **22. Intenção e revalidação na confirmação** — LM RN02, RN05–RN07
  `shared/intencao.ts`: montar e ler os 4 parâmetros **exclusivamente com `URLSearchParams`**
  (`set`/`get`), preservando o ISO 8601 com fuso — inclusive offset positivo (`+` serializado
  como `%2B` e lido intacto). `ConfirmarAgendamento.tsx`: revalidação via
  `GET /api/publico/profissionais/{id}`, erro claro para intenção inválida, 409 → mensagem +
  `SeletorHorarios` recarregado no card de erro.
- [x] **23. Testes do fluxo** — LM RN01–RN08, critérios 7–11
  `intencao.test.tsx`: `/agendar/confirmar` sem sessão redireciona para `/cadastro`; **demais
  rotas protegidas (ex.: `/minhas-consultas`) continuam indo para `/login`**; preservação da
  intenção entre cadastro, login e **atualização da página (F5 — intenção relida da URL)**;
  retorno após cadastro (login automático); retorno após login; **offset positivo com `+`
  preservado intacto na ida e na volta pela URL**; ids inválidos/adulterados; 409 com novos
  horários; sem criação automática antes do clique. `auth.test.tsx` estendido.
- [ ] Commit: `agendamento: intenção preservada e revalidação do horário` (Spec: LM)

## Fase 6 — Modernização da área do paciente

- [x] **24. Minhas consultas** — LM §Modernização
  Cards com data/hora em destaque, badge de status, abas segmented, Modal de cancelamento;
  comprovante PDF, exportação .ics e avaliação preservados.
- [x] **25. Remarcar** — LM §Modernização
  Visual do seletor + resumo.
- [x] **26. Notificações** — LM §Modernização
  Central acionável; sino com ícone SVG e contador.
- [x] **27. Lista de espera** — LM §Modernização
  Formulário em card destacado; inscrições com critérios e status; oportunidades com contagem
  regressiva em destaque.
- [x] **28. Testes** — LM critérios 12–14
  Suites agendamento, remarcar, notificacoes, espera e avaliacoes verdes.
- [ ] Commit: `paciente: modernização visual das telas` (Spec: LM)

## Fase 7 — Modernização de profissional, recepção e administração

- [x] **29. Profissional** — LM §Modernização
  AgendaProfissional (linha do tempo, cor por status) com `AcoesAtendimento.tsx` (ações de
  chamar, finalizar com anotação e ver anotação), Disponibilidade (grade por dia, bloqueios),
  MinhasAvaliacoes (média em destaque).
- [x] **30. Recepção** — LM §Modernização
  FilaDoDia (cards por estado), AgendarRecepcao (stepper 1–2–3), PainelEspera (abas com
  contagens).
- [x] **31. Administração** — LM §Modernização
  AdminUnidades, AdminEspecialidades, AdminProfissionais, AdminFeriados, VinculosRecepcao e
  ListaAdmin (tabelas respiráveis, ações por linha, formulários em duas colunas, Modal para
  ações destrutivas).
- [x] **32. Testes** — LM critérios 12–14
  Suites agenda, atendimento, admin e recepcao verdes.
- [ ] Commit: `profissional-recepcao-admin: modernização visual` (Spec: LM)

## Fase 8 — Revisão final, acessibilidade, testes e build

- [x] **33. Passagem de acessibilidade e responsividade** — LM §Acessibilidade
  Teclado, foco visível, contraste, rótulos, skip-link; menu mobile; tabelas → cards;
  formulários empilhando; verificação manual em 400/768/1280 px; dark mode consistente; textos em
  português.
- [x] **34. Suítes completas e build** — LM critério 14
  `pytest` e `npm test` verdes; `npm run build` verde; CI verde.
- [x] **35. README** — LM
  Atualizar telas e identidade visual.
- [ ] Commit: `revisao: acessibilidade, responsividade e build` (Spec: LM)

---

## Fora do escopo (não implementar)

- Dashboards, perfil do paciente, gestão de usuários e configurações (admin).
- Mudanças em regras de agendamento, migrations, Lista de Espera, Avaliações, check-in e
  atendimento.
- Novas dependências npm; novos endpoints; novas páginas institucionais; dados fictícios.
