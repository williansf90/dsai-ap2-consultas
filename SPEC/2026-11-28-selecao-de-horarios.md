# Seleção de Horários por Dia e Calendário (2026-11-28)

Melhoria da interface de escolha de horários livres: em vez de empilhar todos os dias e
horários na mesma página, o `SeletorHorarios` passa a navegar por dias (faixa semanal com
contagem de horários) e oferece um calendário mensal para escolher outra data. Complementa
`SPEC/2026-09-30-agenda-e-disponibilidade.md` (de onde vêm os horários livres),
`SPEC/2026-09-30-agendamento.md` (fluxo de confirmação, intocado),
`SPEC/2026-09-30-busca.md` (próximo horário livre e janela de 31 dias) e
`SPEC/2026-11-27-landing-e-modernizacao.md` (design system e reutilização do
`SeletorHorarios`).

## 1. Objetivo

Transformar a seleção de horários numa experiência moderna e compacta: o usuário vê uma
faixa de dias com quantos horários cada um tem, troca de dia instantaneamente (sem
recarregar a página e sem novas requisições quando os dados já estão em cache), consulta um
calendário mensal para escolher outra data e vê somente os horários do dia selecionado numa
grade responsiva.

## 2. Escopo

### Dentro do escopo

- Faixa compacta de navegação por dias (semana atual contendo o dia selecionado) com dia da
  semana, número do dia e contagem de horários disponíveis.
- Navegação entre semanas (setas anterior/próxima), limitada às semanas com horários.
- Botão "Escolher outra data" com calendário mensal leve (sem dependências novas).
- Grade responsiva de horários do dia selecionado, preservando o visual atual dos botões.
- Estados de carregamento, erro (com "Tentar novamente") e vazio preservados.
- Testes frontend novos e regressão das suítes existentes.

### Fora do escopo (sem alterar specs históricas)

- Alterações em regras de agendamento, disponibilidade, permissões, migrations ou endpoints
  do backend (`POST /consultas`, `GET /horarios-livres` e regras da spec de agendamento
  permanecem exatamente como estão).
- Reserva temporária de horário (continua não existindo).
- Novas dependências npm (nenhuma).
- Alteração do contrato (props) do `SeletorHorarios` — as cinco telas que o reutilizam
  continuam funcionando sem mudanças nelas.

## 3. Situação atual (análise)

- `SeletorHorarios` (`src/frontend/src/features/agenda/SeletorHorarios.tsx`) busca
  `GET /api/publico/profissionais/{id}/horarios-livres?tipo_consulta_id=&de=&ate=` com a
  janela hoje → hoje+30 dias (máximo do backend: 31 dias) via react-query, com chave
  `["horarios", profissionalId, tipoConsultaId, de]`, e empilha todos os dias em seções
  `section.horarios-dia`, com botões `.horarios` (`aria-pressed` no selecionado, `title`
  com a unidade).
- Reutilizado em: Landing (`SecaoHorarios`), perfil público (`PaginaProfissional`),
  remarcação (`Remarcar`), recepção (`AgendarRecepcao`) e na escolha de outro horário após
  409 (`ConfirmarAgendamento`). A Landing filtra por unidade client-side via `unidadeId`.
- O fluxo de confirmação é propriedade das páginas: elas recebem o `HorarioLivre` (com o
  ISO completo de `inicio`) e montam a intenção com `URLSearchParams` (o `+` de offsets
  positivos vira `%2B`) — o seletor não faz POST e não navega.
- Fuso: `America/Sao_Paulo` via `shared/datas.ts` (`diaLocal` para agrupar por dia,
  `Intl` para formatar) — reutilizado, sem mudanças.

## 4. Comportamento proposto

### 4.1 Dados e cache (RN1)

- **RN1.1** — Mantém a query react-query existente (mesma URL, mesma chave
  `["horarios", profissionalId, tipoConsultaId, de]`, mesma janela hoje → hoje+30): o cache
  já existente continua válido e nenhuma requisição nova é feita ao trocar de dia, trocar
  de semana ou abrir o calendário dentro da janela carregada.
- **RN1.2** — Trocar de dia é estado local do componente: nenhum `window.location.reload`,
  nenhuma navegação e nenhum POST.
- **RN1.3** — O filtro `unidadeId` continua client-side, aplicado antes do agrupamento por
  dia — contagens da faixa e horários exibidos respeitam a unidade escolhida.
- **RN1.4** — Agrupamento por dia em `America/Sao_Paulo` (`agruparPorDia`, mantido e
  ordenado por data); o ISO completo do horário (`inicio`/`fim`, com deslocamento UTC e
  sinal) é repassado intacto às páginas, que continuam montando a URL com
  `URLSearchParams`.

### 4.2 Faixa de navegação por dias (RN2)

- **RN2.1** — A faixa mostra a semana (segunda a domingo, consistente com `DIAS` de
  `shared/datas.ts`) que contém o dia selecionado; cada dia exibe dia da semana (abreviado)
  e número.
- **RN2.2** — Dias com horários são botões habilitados e mostram a contagem de horários
  disponíveis naquele dia; dias sem horários aparecem desabilitados. Não há empilhamento de
  todos os dias e horários na página.
- **RN2.3** — O dia selecionado tem destaque visual claro e `aria-pressed="true"`;
  o nome acessível de cada dia inclui data completa e contagem (leitores de tela).
- **RN2.4** — Setas "Semana anterior"/"Próxima semana" movem para a semana anterior ou
  seguinte que tenha horários; ficam desabilitadas quando não há dias com horários naquela
  direção. Ao trocar de semana, o dia selecionado passa a ser o dia mais próximo com
  horários da nova semana (mesmo dia da semana, ou o vizinho mais próximo).
- **RN2.5** — Dia selecionado inicial: o primeiro dia (cronológico) com horários dos dados
  carregados. Quando os dados mudam (troca de profissional, tipo ou unidade) e o dia
  selecionado deixa de ter horários, a seleção recai no primeiro dia com horários — sem
  `useEffect`, por derivação.

### 4.3 Calendário mensal (RN3)

- **RN3.1** — Botão "Escolher outra data" (ícone `calendario` de `shared/ui/Icone`) abre o
  calendário no `Modal` compartilhado (foco aprisionado, Escape e clique no fundo fecham,
  foco retorna ao botão).
- **RN3.2** — Grade mensal com cabeçalhos de dia da semana (segunda a domingo) e navegação
  "Mês anterior"/"Próximo mês", limitada aos meses da janela consultável carregada
  (hoje → hoje+30).
- **RN3.3** — Dias com horários são habilitados e marcados visualmente (indicador de
  disponibilidade); dias sem horários são desabilitados.
- **RN3.4** — Datas passadas ou fora do período consultável (antes de `de` ou depois de
  `ate` da janela carregada) são desabilitadas — como `de` é hoje, o passado nunca é
  selecionável; a API não devolve horários passados.
- **RN3.5** — O dia selecionado aparece marcado no calendário (`aria-current="date"`);
  clicar num dia disponível seleciona o dia, fecha o modal e exibe os horários daquele dia.
- **RN3.6** — Calendário implementado de forma leve no projeto (sem instalar dependências),
  com células como botões nativos (navegáveis por teclado).

### 4.4 Grade de horários (RN4)

- **RN4.1** — Somente os horários do dia selecionado aparecem, numa grade responsiva
  (`auto-fill`; no celular 2–3 colunas), em seção `role="region"` com
  `aria-label` = data formatada do dia (identificação por leitores de tela e regressão).
- **RN4.2** — Os botões mantêm o padrão visual atual (classes `.horarios`/`.horarios button`
  existentes, seleção com `aria-pressed="true"` e fundo teal) e continuam mostrando a
  unidade quando o profissional atende em mais de uma.
- **RN4.3** — Duração, preço e tipo de consulta continuam exibidos pelas páginas (seletor
  de tipo e resumo de confirmação) — o seletor não os altera nem os esconde.
- **RN4.4** — Selecionar horário apenas chama `aoSelecionar` (fluxo existente de
  confirmação); nenhum POST de agendamento é disparado ao selecionar.

### 4.5 Responsividade e acessibilidade (RN5)

- **RN5.1** — Desktop: faixa horizontal de dias + grade de horários; tablet: faixa e grade
  adaptadas à largura; celular: faixa deslizável horizontalmente e horários em 2–3 colunas.
- **RN5.2** — Toda ação operável por teclado (botões nativos, `focus-visible` existente);
  calendário com foco aprisionado pelo Modal e Escape para fechar.
- **RN5.3** — Dia e horário selecionados identificados para leitores de tela
  (`aria-pressed`, `aria-current="date"`, nomes acessíveis completos); ícones decorativos
  com `aria-hidden` ou rótulo.
- **RN5.4** — Tema claro e escuro preservados (somente tokens CSS, como hoje).
- **RN5.5** — Área de toque mínima de 44 px em dispositivos de toque (regra existente).

## 5. Frontend

- `src/frontend/src/features/agenda/SeletorHorarios.tsx` — reescrito internamente com:
  faixa de dias (semana + setas), botão "Escolher outra data", Modal com calendário mensal
  e grade de horários do dia selecionado. Contrato (props, `agruparPorDia`, `HorarioLivre`)
  preservado.
- Novo componente `src/frontend/src/features/agenda/CalendarioHorarios.tsx` — calendário
  mensal presentacional (props: dias com horários, dia selecionado, limites `de`/`ate`,
  callback de escolha).
- `src/frontend/src/estilos.css` — novas classes para a faixa, contagens, calendário e
  grade (tokens existentes; regras responsivas nos breakpoints do projeto).
- Nenhuma alteração nas cinco páginas que reutilizam o seletor; nenhum endpoint ou
  dependência nova.

## 6. Critérios de aceitação

Cada critério vira pelo menos um teste (Vitest + Testing Library em
`tests/frontend/seletorHorarios.test.tsx`, além das suítes existentes como regressão).

1. A faixa mostra os dias da semana (dia da semana + número) e a contagem de horários por
   dia; somente os horários do dia selecionado são exibidos na `region` da data.
2. O dia selecionado inicial é o primeiro dia com horários; ao trocar de dia, os horários
   do novo dia aparecem instantaneamente, sem nova chamada à API e sem recarregar a página
   (nenhum `window.location.reload`; contagem de chamadas a `/horarios-livres` permanece 1).
3. "Semana anterior"/"Próxima semana" navegam entre as semanas com horários e ficam
   desabilitadas quando não há dias com horários na direção.
4. "Escolher outra data" abre o calendário; dias sem horários, dias passados e dias fora da
   janela consultável ficam desabilitados; dias com horários ficam habilitados e marcados;
   escolher um dia fecha o calendário e mostra os horários do dia.
5. Selecionar um horário marca `aria-pressed="true"` e chama `aoSelecionar` com o ISO
   completo preservado (inclusive offset positivo `+01:00`), sem nenhum POST.
6. O filtro `unidadeId` altera contagens e horários exibidos; estados de carregamento, erro
   ("Tentar novamente") e vazio ("Sem horários livres… próximos 30 dias") seguem como hoje.
7. Regressão: suítes completas de frontend e backend verdes e build de produção passando;
   as telas que reutilizam o seletor continuam com os fluxos de confirmação atuais.
