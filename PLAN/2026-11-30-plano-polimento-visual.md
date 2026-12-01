# Plano — Polimento visual do MarcaConsulta (2026-11-30)

Spec: `SPEC/2026-11-30-polimento-visual-e-responsividade.md`

## Estratégia (prazo curto)

1. **Prioridade 1 — Horários (impacto imediato):** reestruturar os cards de horários
   do `SeletorHorarios` (horário em destaque + unidade em linha secundária), grade
   `auto-fill`/`minmax` responsiva (2 colunas no celular), estados visuais e a faixa
   de dias. Sem tocar na lógica.
2. **Prioridade 2 — Identidade global:** evoluir os design tokens e os componentes
   base em `estilos.css` (botões, campos, cards, tabelas, modais, navegação, badges,
   alertas) — isso cascateia para todas as telas sem reescrever páginas.
3. **Prioridade 3 — Telas de apresentação:** ajustes pontuais em páginas que usam
   padrões fora do sistema (botões de perigo `.destructivo`, dashboards, landing,
   login/cadastro, agenda, painéis).
4. **Prioridade 4 — Validação:** temas claro/escuro, responsividade via CSS review,
   `npm test`, `npm run build`, screenshot quando ferramenta disponível.

## Decisões técnicas

- Manter o sistema CSS atual (variáveis globais, classes utilitárias) — **não criar
  segundo design system**; sem Tailwind/CSS Modules novos, sem dependências novas.
- Usar apenas a fonte Inter já carregada no `index.html`.
- Estados hover/focus com cores explícitas (sem `filter: brightness()`), transições
  curtas, `prefers-reduced-motion` respeitado.
- Nada de `!important`, seletores globais destrutivos ou CSS contraditório no fim do
  arquivo.
- Comportamento: **nenhuma** mudança de lógica, rotas, permissões ou contratos.

## Git

- Staging somente dos arquivos do refinamento visual + SPEC/PLAN/TASKS deste trabalho.
- Um único commit ao final (mensagem e trailers definidos na spec). Sem push/deploy.
- Alterações locais preexistentes (PLAN/TASKS/relatórios de outras partes,
  `captura_de_tela_de_referencia.png`, `tsconfig.tsbuildinfo`) ficam intactas e fora
  do commit.
