# Landing Page e Modernização Visual (V1)

Data: 2026-11-27
Status: aguardando revisão (nenhum commit até revisão)
Base: análise técnica e arquitetural concluída em 2026-11-27; decisões de identidade visual
definidas nesta documentação.

## Contexto

O MarcaConsulta já funciona de ponta a ponta: agendamento, cancelamento/remarcação, check-in,
atendimento, fila da recepção, avaliações, lista de espera, notificações e exportação iCal estão
implementados e testados. Esta parte **moderniza integralmente a experiência visual** e cria uma
**Landing Page pública profissional** na rota `/`, sem alterar regras de negócio, migrations ou
fluxos existentes.

A Landing permite que qualquer visitante pesquise profissionais e consulte horários livres **sem
autenticação**; o agendamento continua exigindo conta, com a **intenção de agendamento preservada**
durante cadastro/login.

## Identidade visual (Healthtech Premium)

### Paleta

| Token | Valor | Uso |
|---|---|---|
| `--mc-navy-900` | `#0B2545` | Marca, hero escuro, botão primário alternativo, títulos de destaque |
| `--mc-navy-700` | `#12325C` | Hover/superfícies escuras secundárias |
| `--mc-teal-700` | `#0F766E` | Ação principal (botões, links, foco, destaque) |
| `--mc-teal-500` | `#14B8A6` | Detalhes e estados ativos sobre superfícies escuras |
| `--mc-teal-50` | `#E4F2F0` | Fundo suave de destaque (badges, seleção) |
| `--mc-fundo` | `#F8FAFC` | Fundo geral |
| `--mc-superficie` | `#FFFFFF` | Cards, header, inputs |
| `--mc-borda` | `#E2E8F0` | Bordas e divisórias |
| `--mc-texto` | `#0F172A` | Texto principal |
| `--mc-suave` | `#64748B` | Texto secundário |
| `--mc-sucesso` | `#15803D` | Sucesso |
| `--mc-aviso` | `#B45309` | Aviso |
| `--mc-erro` | `#B91C1C` | Erro |

### Contraste

- Texto ≥ 4,5:1 (≥ 3:1 para texto grande); indicadores de estado e elementos de UI ≥ 3:1.
- Pares de referência verificados: branco sobre `--mc-navy-900` ≈ 13,9:1; branco sobre
  `--mc-teal-700` ≈ 4,8:1; `--mc-suave` sobre branco ≈ 4,7:1.
- `#0D9488` (teal-600) **não** pode receber texto branco (≈ 3,4:1) — botões com texto branco usam
  teal-700 ou navy-900.

### Tipografia, espaçamento e forma

- Fonte: **Inter** (400/500/600/700) via Google Fonts (`display=swap`), fallback
  `system-ui, -apple-system, "Segoe UI", sans-serif`. Sem pacotes npm novos.
- Escala tipográfica: 0,8125 / 0,875 / 1 / 1,125 / 1,25 / 1,5 / 2 / 2,5 rem
  (captions, corpo, subtítulos, títulos).
- Espaçamento: escala de 4 px — `--mc-esp-1..8` = 4, 8, 12, 16, 24, 32, 48, 64.
- Raios: 8 px (controles), 12 px (cards), 999 px (badges, avatares).
- Sombras discretas: `--mc-sombra-sm/md/lg` (lg reservada para modais e header sticky).
- Alturas: 40 px (controles padrão), 48 px (CTA/hero); área de toque mínima de 44 px.
- Breakpoints mobile-first: 640, 768, 1024, 1280 px.

### Modo escuro

O sistema mantém o suporte atual a `prefers-color-scheme` (modo escuro), implementado
exclusivamente por tokens; o modo claro é a referência da identidade. Nenhum componente usa cor
literal fora dos tokens — a identidade permanece consistente nos dois modos.

## Design system e componentes compartilhados

- CSS puro: `src/frontend/src/estilos.css` permanece o único arquivo, reorganizado em camadas:
  (1) tokens; (2) base/reset; (3) componentes; (4) utilitários. As classes atuais (`.cartao`,
  `.formulario`, `.acoes`, `.status-*`, `.abas`, `.erro`, `.sucesso`, `.suave`, `.horarios`,
  `.tabela-rolagem`) continuam existindo como alias — nenhuma tela fica sem estilo durante a
  migração.
- Componentes React compartilhados em `src/frontend/src/shared/ui/`:
  - `Icone.tsx` — ícones SVG inline próprios (stroke, viewBox 24): busca, calendário, relógio,
    localização, telefone, sino, menu, fechar, seta esquerda/direita, chevron, usuário, check,
    alerta, estrela (cheia/vazia) e ícones de especialidades (coração, cérebro, olho, dente, osso,
    pulmão, criança, estetoscópio + fallback genérico). **Proibido emoji para representar ações e
    funcionalidades** — substitui o 🔔 e os glifos ←/→/★/☆ existentes.
  - `Modal.tsx` — `role="dialog"`, `aria-modal`, foco aprisionado, Escape e clique no backdrop
    fecham, foco retorna ao disparador; substitui todos os `window.confirm` (Minhas consultas,
    Minhas inscrições, Fila do dia).
  - `Paginacao.tsx` — substitui os 6 blocos de paginação duplicados (ResultadosBusca,
    MinhasAvaliacoes, CentralNotificacoes, Oportunidades, PainelEspera, ListaAdmin).
  - `EstadoVazio.tsx` e `Spinner.tsx` — estados padronizados de vazio e carregamento.
- Componentes visuais padronizados por **classes** (botões e inputs continuam elementos nativos
  estilizados — sem biblioteca de componentes):
  - **Botões**: `.botao` primário (teal-700 ou navy-900, texto branco), `.botao-secundario`
    (outline teal), `.botao-terciario` (texto). Hierarquia clara: no máximo um primário por tela.
    Estados: hover, active, `focus-visible` (anel de 2 px), disabled, loading.
  - **Inputs/Selects**: `.campo` (rótulo + controle + erro); erro ligado por `aria-describedby`.
  - **Cards**: `.cartao` com borda suave e sombra discreta.
  - **Badges**: `.badge` + variantes de status (preservando os status atuais).
  - **Tabelas**: `.tabela` com variante "card" para mobile.
  - **Alertas**: `.alerta` (erro/sucesso/aviso) com `role="alert"`/`role="status"`.
  - **Navegação**: header com menu mobile (drawer com `aria-expanded` e gestão de foco).
  - **Estados vazios e mensagens de erro**: texto em português orientando a próxima ação.

## Landing Page pública (rota `/`)

A Landing substitui a Home atual; o conteúdo da Home vira o Hero; `/busca` continua existindo como
página de resultados, inalterada em contrato.

### Header
Marca MarcaConsulta; âncoras: Início, Especialidades, Profissionais, Como funciona; ações: Entrar,
Criar conta. Sticky; menu hamburger no mobile.

### Hero
Título exato: "Sua saúde merece cuidado e praticidade." Subtítulo exato: "Encontre profissionais,
consulte horários disponíveis e agende sua próxima consulta." Busca pública por especialidade,
unidade, nome do profissional e data — **reutiliza o `FormularioBusca` existente**, que carrega
`GET /api/publico/filtros` e envia os filtros para `/busca` na URL.

### Especialidades
Cards com as especialidades reais de `GET /api/publico/filtros` e ícones do mapa client-side
(`shared/especialidades.ts`, com fallback genérico — o banco não guarda ícone e não haverá
migration). Clique → `/busca?especialidade_id=…`. Estado vazio quando não houver especialidades.

### Profissionais
Cards com dados reais de `GET /api/publico/profissionais`: nome, foto (`foto_url`; fallback com
iniciais quando nula), especialidades, nota média, **quantidade de avaliações** (ver ajuste de
contrato abaixo), unidades e link para `/profissionais/:id`. Sem dados fictícios; estado vazio com
convite à busca.

### Horários disponíveis
Seletor de profissional (ativos de `GET /api/publico/profissionais`) + tipo de consulta (de
`GET /api/publico/profissionais/{id}`) + **`SeletorHorarios` reutilizado** (componente também usado
no perfil público, na remarcação e na recepção). Horários agrupados por dia no fuso de São Paulo.
CTA "Agendar consulta" inicia o fluxo da seção seguinte.

### Como funciona
Quatro passos: 1. Encontre um profissional. 2. Escolha um horário. 3. Crie sua conta ou entre.
4. Confirme sua consulta.

### Lista de espera
Resumo do recurso (aviso de horário compatível, aceite explícito, sem reserva) com CTA "Criar
conta" → `/cadastro`; a inscrição em si permanece na área autenticada (`/espera/inscricoes`).

### Rodapé
Marca, âncoras de navegação, acesso (Entrar/Criar conta) e nota de privacidade (LGPD). **Sem dados
de contato fictícios**: o sistema não possui contato institucional no banco; contatos reais
aparecem somente nos perfis públicos (telefone da unidade). Não criar páginas institucionais novas
nesta parte.

## Fluxo de agendamento com cadastro obrigatório

- RN01. O visitante consulta disponibilidade **sem autenticação** (Landing e perfil público).
- RN02. Clicar em "Agendar consulta" navega para
  `/agendar/confirmar?profissional=<id>&tipo=<id>&unidade=<id>&inicio=<ISO 8601 com fuso>` —
  a intenção contém **somente** esses identificadores e o horário; nada sensível. A URL é montada
  e lida com `URLSearchParams` (`set`/`get` + `toString()`), que codifica o `+` de offsets
  positivos como `%2B` — **nunca** concatenar o valor diretamente na query string.
- RN03. Sem sessão, `RotaProtegida` redireciona a rota de agendamento para `/cadastro` com
  `state {de: <pathname + search>}`; as demais rotas protegidas continuam indo para `/login`.
- RN04. O cadastro oferece o link "Já tenho conta" → `/login` preservando o mesmo `state`; o login
  preserva a intenção (comportamento atual). Após cadastro (login automático) ou login, o usuário
  retorna à confirmação com a seleção intacta.
- RN05. A confirmação (`/agendar/confirmar`) revalida a intenção consultando
  `GET /api/publico/profissionais/{id}` (ids existentes e coerentes entre si) e mostra o resumo.
  Nenhuma consulta é criada sem o clique explícito em "Confirmar". **Não há reserva temporária.**
- RN06. O backend é a única fonte de verdade: parâmetros do navegador são tratados como não
  confiáveis; `POST /api/consultas` (endpoint e serviço existentes, sem alteração de regras)
  revalida profissional ativo, tipo pertencente à especialidade do profissional, unidade vinculada,
  horário na grade e livre (lock anti-corrida), antecedência de 2 h e limites do paciente.
- RN07. Horário ocupado (409): mensagem clara em português e `SeletorHorarios` recarregado no mesmo
  card de erro, para escolher outro horário do mesmo profissional.
- RN08. Não criar endpoints novos para este fluxo.

## Ajuste mínimo de contrato público (backend)

A seção Profissionais da Landing exige "quantidade de avaliações"; a listagem
`GET /api/publico/profissionais` devolve hoje apenas `nota_media`. Ajuste **aditivo** — sem
endpoint novo, sem migration e sem mudança nas regras de Avaliações (o total já é calculado em
`reputacoes()` e simplesmente não era devolvido):

- `app/busca/schemas.py`: campo `total_avaliacoes: int` em `ResultadoBusca`.
- `app/busca/service.py`: preencher com o total já calculado para cada profissional.
- Testes: `tests/backend/test_busca.py` (campo presente e correto; 0 quando não há avaliações) e
  `tests/frontend/busca.test.tsx` (card exibe o total).

## Modernização das áreas existentes

Modernização **apenas visual** — nenhuma regra de negócio, permissão ou endpoint muda.
**Não criar** dashboards, perfil do paciente, gestão de usuários ou configurações (não existem
hoje; estão fora do escopo).

### Paciente
- **Minhas consultas**: cards com data/hora em destaque, badge de status, ações em botões
  secundários; abas como segmented control; cancelamento via Modal; comprovante PDF e exportação
  .ics preservados; avaliação com estrelas SVG.
- **Remarcar**: visual do seletor + resumo.
- **Notificações**: central com itens acionáveis; sino com ícone SVG e contador.
- **Lista de espera**: formulário de inscrição em card destacado; inscrições com critérios e
  status; oportunidades com contagem regressiva em destaque.
- **Busca e agendamento**: cobertos pelas fases 3–5 do plano.

### Profissional
- **Agenda**: linha do tempo escaneável, cor por status, ações de atendimento claras (componente
  `AcoesAtendimento.tsx`).
- **Disponibilidade**: grade semanal em cards por dia; bloqueios com ícone e motivo.
- **Avaliações**: média em destaque com estrelas; lista das avaliações recebidas.

### Recepção
- **Fila do dia**: cards por consulta com estado visual (chegada, atraso), seletor de unidade em
  destaque.
- **Marcar para paciente**: visual de stepper (1 paciente → 2 profissional/horário → 3 confirmar).
- **Painel da lista de espera**: abas com contagens e filtros.

### Administração
- Unidades, Especialidades/tipos, Profissionais, Feriados e Vínculos da recepção: tabelas com
  linhas respiráveis, ações por linha, formulários em duas colunas no desktop, confirmações
  destrutivas via Modal.

## Acessibilidade e responsividade

- **Teclado**: toda ação alcançável e operável por teclado; ordem de foco lógica; Modal aprisiona
  o foco e o devolve ao disparador; menu mobile com gestão de foco.
- **Foco visível**: `focus-visible` com anel de 2 px teal em todos os controles.
- **Contraste**: conforme a seção Identidade visual.
- **Rótulos**: todo input/select com rótulo acessível; erros ligados por `aria-describedby`;
  mensagens dinâmicas com `role="alert"`/`role="status"`.
- **Estados interativos**: hover/active/disabled/loading perceptíveis além da cor (ícone, texto).
- **Menu mobile**: drawer com `aria-expanded`, botão de fechar e foco gerenciado.
- **Tabelas no mobile**: `overflow-x` como fallback + variante "card" para as listas operacionais
  (fila, agenda, admin).
- **Formulários responsivos**: grid `auto-fit` que empilha abaixo de 640 px.
- **Preferências**: `prefers-reduced-motion` respeitado; modo escuro via tokens.

## Critérios de aceitação (cada um vira pelo menos um teste)

1. Landing: rota `/` pública, sem login, com header, hero (título e subtítulo exatos),
   especialidades reais, profissionais reais, horários, como funciona, lista de espera e rodapé.
2. Busca do hero carrega `GET /api/publico/filtros` e envia os filtros para `/busca` na URL, sem
   autenticação.
3. Especialidades: exibidas a partir da API, com ícones do mapa client-side; clique leva a
   `/busca?especialidade_id=…`.
4. Profissionais: cards com foto (ou fallback de iniciais), especialidades, nota média, total de
   avaliações, unidades e link para o perfil; nenhum dado fictício; estado vazio adequado.
5. Horários: seleção de profissional/tipo + `SeletorHorarios` com horários reais agrupados por dia
   no fuso de São Paulo; CTA navega para `/agendar/confirmar` com os 4 parâmetros.
6. Conversão UTC → America/Sao_Paulo correta em todas as exibições (reusa `shared/datas.ts`).
7. Sem sessão, `/agendar/confirmar?…` redireciona para `/cadastro` preservando a intenção; demais
   rotas protegidas continuam indo para `/login`.
8. Cadastro concluído → login automático → retorno à confirmação com a seleção intacta; login a
   partir do link "Já tenho conta" → idem; a atualização da página (F5) mantém a intenção, que
   vive nos parâmetros da URL.
9. Confirmação revalida a intenção (ids inexistentes/incoerentes → erro em português) e só cria a
   consulta após o clique explícito em "Confirmar".
10. `POST /consultas` permanece a única validação definitiva (regras atuais intactas); 409 →
    mensagem clara + novos horários do mesmo profissional.
11. Rotas protegidas e permissões por perfil permanecem como hoje (matriz de testes existente
    verde).
12. Design system: tokens aplicados em todas as telas; sem emojis de ação; Modal substitui os
    `window.confirm`; Paginacao padronizada; contraste e foco verificados.
13. Responsividade verificada em 400/768/1280 px (menu mobile, tabelas, formulários).
14. Regressão: suítes completas de backend e frontend verdes em todas as fases; build de produção
    passa.

## Fora do escopo

- Alterações nas regras de negócio do agendamento (limites, prazos, status, bloqueios).
- Alterações nas migrations.
- Alterações na Lista de Espera e nas Avaliações (regras e endpoints — exceto a exposição aditiva
  de `total_avaliacoes` em `app/busca`, descrita acima).
- Alterações nos fluxos de check-in e atendimento.
- Novos módulos administrativos (dashboards, perfil do paciente, gestão de usuários,
  configurações).
- Novas integrações externas e novas dependências npm.
- Páginas institucionais novas (sobre, termos, contato); dados de contato fictícios.
- Novos endpoints de busca agregada (ex.: horários livres sem profissional).
