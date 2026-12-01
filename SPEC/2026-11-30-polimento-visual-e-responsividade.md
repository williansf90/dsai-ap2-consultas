# Polimento visual, identidade e responsividade do frontend

- **Data:** 2026-11-30
- **Parte:** Frontend (visual/UX apenas)
- **Status:** Concluído (validação: 346 testes, build, medições CDP e screenshots)
- **Substitui:** nenhuma spec — não altera regras de negócio nem contratos de API

## Objetivo

Última grande atualização visual do MarcaConsulta antes da entrega/apresentação:
aparência de produto SaaS profissional, moderno, consistente e responsivo, preservando
a identidade verde-água/turquesa existente e **sem alterar nenhuma lógica de negócio**,
permissão, rota, contrato de API ou comportamento funcional.

## Critérios de aceitação

### A. Cards de horários disponíveis (página pública do profissional)

1. Cada card exibe o **horário em destaque na primeira linha** e o **nome da unidade
   em tipografia secundária na segunda linha** (conteúdo organizado verticalmente,
   sem texto espremido nem sobreposição).
2. Grade responsiva com `auto-fill`/`minmax`: múltiplas colunas no desktop, ~3–4 em
   tablet, **2 no celular**; nenhum card causa overflow horizontal; nenhuma quantidade
   fixa de colunas independente do espaço.
3. Estados visuais claros: disponível (borda discreta), hover elegante, selecionado
   (destaque evidente e leve), foco visível por teclado, carregamento e ausência
   de horários.
4. A lógica de seleção/agendamento, disponibilidade, unidade e duração **não muda**.
   Os testes existentes de `SeletorHorarios` continuam passando.

### B. Navegação de datas

5. Faixa de dias alinhada, dia selecionado em destaque, contagem de horários legível,
   setas de navegação e botão "Escolher outra data" bem espaçados no desktop e no
   celular (faixa deslizável preservada).

### C. Identidade visual global

6. Cores: paleta teal/navy refinada com uso coerente (primária, secundária, fundos,
   superfícies, bordas, textos, sucesso/aviso/erro/informação, desabilitado) e bom
   contraste nos **dois temas** (claro e escuro), sem preto absoluto no escuro e sem
   branco excessivamente brilhante no claro.
7. Tipografia: hierarquia consistente (títulos de página, seção, card, corpo,
   descrição, label, valores, datas), mantendo a fonte Inter já usada.
8. Botões: primário/secundário/terciário/ícone/perigo com dimensões, bordas,
   tipografia e estados (hover, foco, desabilitado, carregando) coerentes.
   Botões de perigo (`.destructivo`) passam a ter identidade própria (vermelho).
9. Formulários: altura de campos, bordas, raio, labels, placeholders, foco, erro e
   desabilitado padronizados.
10. Cards/superfícies: bordas, arredondamento, sombras discretas e espaçamento
    uniformes; indicadores com valor em destaque e hierarquia clara.
11. Tabelas: cabeçalho legível, espaçamento de células, hover de linha, badges de
    status, paginação, filtros e estados vazios organizados; em telas menores,
    rolagem horizontal controlada (`.tabela-rolagem`).
12. Navegação: cabeçalho autenticado com indicação da página atual, estados de hover
    e seleção coerentes, sem alterar permissões nem remover opções.
13. Modais/notificações: aparência consistente e discreta; modal utilizável em telas
    pequenas (folha inferior no celular).

### D. Temas e responsividade

14. Os dois temas mantêm a mesma hierarquia visual; alternância e persistência
    (`localStorage`/`data-tema`) preservadas como estão.
15. Sem overflow horizontal indevido nas larguras 1920/1366/768/390/360; grids,
    tabelas, menus e formulários utilizáveis.

## Fora do escopo

- Qualquer mudança em backend, migrations, regras de agendamento, autenticação,
  permissões, validações, fluxos financeiros, prontuário, convênios, notificações,
  integrações, estoque ou contratos de API.
- Novas funcionalidades, novas dependências pesadas, refatoração arquitetural.
- Alteração da marca ou substituição da identidade teal/navy.

## Validação

- `npm test` (Vitest) com todos os testes de frontend passando.
- `npm run build` (TypeScript + Vite) sem erros.
- Inspeção visual das telas principais (Playwright não está instalado no projeto;
  se não for viável automatizar, registrar como pendência no relatório).
- Um único commit ao final, mensagem `style(ui): polish visual identity and
  responsive layouts`, trailers `Agent: Claude Code` e `Scope: frontend visual
  refinement`. Sem push, sem deploy, sem reescrever histórico.
