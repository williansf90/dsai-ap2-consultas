# Plano — Landing Page e Modernização Visual (2026-11-27)

Spec: [`SPEC/2026-11-27-landing-e-modernizacao.md`](../SPEC/2026-11-27-landing-e-modernizacao.md)
Tarefas: [`TASKS/2026-11-27-tarefas-landing-e-modernizacao.md`](../TASKS/2026-11-27-tarefas-landing-e-modernizacao.md)

## 1. Escopo

Oito fases: design system → estrutura da Landing → busca e profissionais → horários → cadastro,
login e continuidade do agendamento → modernização do paciente → modernização de
profissional/recepção/admin → revisão final. Nenhum código será escrito antes da revisão desta
documentação; a spec entra em commit antes da Fase 1 (AGENTS.md).

## 2. Fases

### Fase 1 — Design system e identidade visual
- **Objetivo**: estabelecer os tokens e os componentes compartilhados sem quebrar nenhuma tela.
- **Arquivos**: `src/frontend/src/estilos.css` (camadas: tokens/base/componentes/utilitários),
  `src/frontend/index.html` (fonte Inter), `src/frontend/src/shared/ui/{Icone,Modal,Paginacao,
  EstadoVazio,Spinner}.tsx`; telas que usam `window.confirm` (MinhasConsultas, MinhasInscricoes,
  FilaDoDia), paginação duplicada (6 telas), emojis/glifos (Sino, AgendaProfissional, Estrelas).
- **Critérios de aceite**: suítes verdes; classes atuais funcionando como alias; contraste
  conforme a spec; sem emojis de ação.
- **Testes**: existentes verdes + novos de Modal (foco/Escape/aria), Paginacao e Icone.
- **Dependências**: spec aprovada.

### Fase 2 — Header, navegação e estrutura da Landing Page
- **Objetivo**: página pública navegável na rota `/`, com header e rodapé próprios.
- **Arquivos**: `src/frontend/src/features/landing/{Landing,PublicoLayout}.tsx`,
  `src/frontend/src/App.tsx` (`/` → Landing), `src/frontend/src/shared/Layout.tsx` (identidade
  nova do menu autenticado), `src/frontend/src/features/busca/Home.tsx` (absorvida e removida).
- **Critérios de aceite**: critério 1 da spec (Landing pública na rota `/`; `/busca` preservada
  conforme §Landing Page).
- **Testes**: `landing.test.tsx` (renderiza sem login, âncoras, menu mobile com `aria-expanded`);
  `home.test.tsx` substituído.
- **Dependências**: Fase 1.

### Fase 3 — Busca pública e apresentação de profissionais
- **Objetivo**: hero com busca real e seções Especialidades e Profissionais com dados reais.
- **Arquivos**: `features/landing/Landing.tsx` (hero/especialidades/profissionais),
  `features/busca/{FormularioBusca,ResultadosBusca}.tsx`,
  `features/clinicas/PaginaProfissional.tsx`, `src/frontend/src/shared/especialidades.ts` (mapa
  nome → ícone), backend `app/busca/{schemas,service}.py` (campo aditivo `total_avaliacoes`),
  `tests/backend/test_busca.py`, `tests/frontend/busca.test.tsx`.
- **Critérios de aceite**: critérios 2, 3 e 4 da spec.
- **Testes**: backend (campo presente/correto; 0 sem avaliações); frontend (cards, fallback de
  foto, estados vazios, total exibido).
- **Dependências**: Fase 2.

### Fase 4 — Consulta e seleção de horários
- **Objetivo**: seção Horários disponíveis reutilizando o `SeletorHorarios`, com CTA que monta a
  URL da intenção.
- **Arquivos**: `features/landing/Landing.tsx`, `features/agenda/SeletorHorarios.tsx` (refino
  visual, sem mudança de contrato).
- **Critérios de aceite**: critérios 5 e 6 da spec (horários reais agrupados por dia em
  America/Sao_Paulo; navegação com os 4 parâmetros).
- **Testes**: `landing.test.tsx` (seção + navegação); agrupamento por dia já coberto em
  `busca.test.tsx` (manter).
- **Dependências**: Fase 3.

### Fase 5 — Cadastro, login e continuidade do agendamento
- **Objetivo**: fluxo completo do documento — agendar → cadastro/login → confirmação → nova
  validação → consulta criada (ou 409 com novos horários).
- **Arquivos**: `src/frontend/src/shared/RotaProtegida.tsx` (destino de redirect configurável,
  usado **somente** na rota de agendamento → `/cadastro`; demais → `/login`),
  `features/auth/{Cadastro,Login}.tsx` (link inverso preservando `state`),
  `src/frontend/src/shared/intencao.ts` (montar/ler/validar os 4 parâmetros com
  `URLSearchParams`), `features/agendamento/ConfirmarAgendamento.tsx` (revalidação + UX do 409).
- **Critérios de aceite**: RN01–RN08 da spec; critérios 7–11.
- **Testes**: `intencao.test.tsx` (redirect sem sessão **somente na rota de agendamento**;
  preservação entre cadastro, login e **atualização da página**; retorno pós-cadastro; retorno
  pós-login; offset `+` do ISO preservado; ids inválidos; 409 com novos horários);
  `auth.test.tsx` estendido (demais rotas protegidas seguem para `/login`); testes de agendamento
  existentes verdes.
- **Dependências**: Fase 4.

### Fase 6 — Modernização da área do paciente
- **Objetivo**: aplicar o design system às telas do paciente.
- **Arquivos**: `features/agendamento/{MinhasConsultas,Remarcar}.tsx`,
  `features/notificacoes/{Sino,CentralNotificacoes}.tsx`,
  `features/espera/{InscricaoForm,MinhasInscricoes,Oportunidades}.tsx`,
  `features/avaliacoes/{Estrelas,AvaliacaoForm}.tsx`.
- **Critérios de aceite**: critérios 12–14 da spec (tokens, sem regressão funcional).
- **Testes**: suites existentes (agendamento, remarcar, notificacoes, espera, avaliacoes) verdes.
- **Dependências**: Fases 1 e 5.

### Fase 7 — Modernização de profissional, recepção e administração
- **Objetivo**: aplicar o design system às demais áreas.
- **Arquivos**: `features/agenda/{AgendaProfissional,Disponibilidade}.tsx`,
  `features/avaliacoes/MinhasAvaliacoes.tsx`, `features/atendimento/{FilaDoDia,AgendarRecepcao,
  AcoesAtendimento,VinculosRecepcao}.tsx`, `features/espera/PainelEspera.tsx`,
  `features/clinicas/{AdminUnidades,AdminEspecialidades,AdminProfissionais,AdminFeriados,
  ListaAdmin}.tsx`.
- **Critérios de aceite**: critérios 12–14 da spec.
- **Testes**: suites existentes (agenda, atendimento, admin, recepcao) verdes.
- **Dependências**: Fase 1 (pode rodar em paralelo com a Fase 6).

### Fase 8 — Revisão final, acessibilidade, testes e build
- **Objetivo**: fechamento de qualidade.
- **Arquivos**: todos; `README.md`.
- **Critérios de aceite**: critérios 12–14 da spec; passagem manual de acessibilidade e
  responsividade em 400/768/1280 px; dark mode consistente; textos em português.
- **Testes**: `pytest` completo, `npm test` completo, `npm run build` verde, CI verde.
- **Dependências**: todas as anteriores.

## 3. Sequência de implementação

1 → 2 → 3 → 4 → 5 → (6 ∥ 7) → 8

As Fases 6 e 7 são independentes entre si e podem ser reordenadas. A modernização é contínua: cada
fase termina com o sistema em funcionamento (nunca "big bang").

## 4. Convenções transversais

- Commit por tarefa: `<parte>: <o que mudou>` com os trailers `Agent: <ferramenta>/<modelo>` e
  `Spec: SPEC/2026-11-27-landing-e-modernizacao.md`.
- `pytest` e `npm test` antes de cada commit; build na Fase 8.
- Classes atuais como alias — nenhuma tela fica sem estilo durante a migração.
- Datas exibidas em America/Sao_Paulo (`shared/datas.ts`); dinheiro em centavos; textos em
  português; nenhuma dependência npm nova.

## 5. Riscos técnicos

- **Regressão visual em massa** (CSS único usado por 30+ componentes): tokens primeiro, classes
  atuais como alias, migração tela a tela com testes verdes entre fases.
- **Troca do `/`**: favoritos e deep links apontam para a Home atual; a busca permanece acessível
  via hero → `/busca`, que não muda de rota.
- **Redirect do RotaProtegida**: mudança sem prop explícita afetaria todas as rotas protegidas;
  somente a rota de agendamento muda para `/cadastro`.
- **Perda de state**: `state.de` guarda `pathname + search` — a intenção vive na URL; nunca
  depender de `state` aninhado.
- **Encoding do offset**: montar e ler a intenção com `URLSearchParams` — concatenar o ISO
  diretamente na query faz o `+` de offsets positivos ser lido como espaço.
- **Fuso horário**: filtros em data local; `inicio` em ISO com fuso; não reformatar o valor vindo
  da API no meio do fluxo.
- **Dados fictícios**: proibidos — a Landing renderiza apenas o que as APIs devolvem, com estados
  vazios.
- **Contraste**: teal-600 com texto branco falha 4,5:1 — usar teal-700/navy-900.
- **Contrato público**: o único ajuste de backend é aditivo (`total_avaliacoes`) e testado; MCP e
  clientes atuais não são afetados.
- **Performance**: `horarios-livres` calcula até 31 dias por chamada; cache do TanStack Query e
  paginação de 10, como hoje.
- **Dark mode**: obrigatório manter; todos os novos componentes usam tokens, nunca cores literais.
- **Processo**: spec em commit antes do código; commits pequenos; revisão humana entre fases.

## 6. Entrega desta etapa

Nesta etapa foram criados apenas os três documentos (`SPEC/`, `PLAN/`, `TASKS/`). Nenhum código de
aplicação foi alterado e nenhum commit, push ou deploy foi feito. A implementação começa após a
revisão desta documentação.
