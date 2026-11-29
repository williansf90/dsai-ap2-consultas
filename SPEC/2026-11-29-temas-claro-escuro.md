# Temas visuais: claro e escuro

Data: 2026-11-29
Status: aguardando revisão (nenhum commit até revisão)
Base: inspeção de `src/frontend/src/estilos.css`, `src/frontend/src/shared/Layout.tsx`, `src/frontend/src/features/landing/PublicoLayout.tsx` e `src/frontend/src/main.tsx`.

## Contexto

O MarcaConsulta já suporta modo escuro, mas exclusivamente através de `prefers-color-scheme` (preferência do sistema), implementado por sobreposição de tokens CSS em `@media (prefers-color-scheme: dark)` em `estilos.css`. Não há controle do usuário, não há persistência de escolha e o tema claro não é de fato o padrão para usuários cujo sistema está em escuro.

Esta parte implementa um sistema global de temas visuais (claro e escuro) controlado pelo usuário, com persistência em `localStorage`, aplicado a toda a aplicação (navegação pública e ambientes autenticados, todos os perfis), sem alterar regras de negócio, autenticação, permissões ou endpoints.

## Objetivo

- Tema claro é o padrão quando não há preferência salva.
- Controle visível para alternar entre claro e escuro, acessível por teclado e leitores de tela.
- Controle disponível na navegação pública (Landing) e nos ambientes autenticados.
- Controle disponível para todos os perfis: visitante, paciente, profissional, recepção e administrador.
- Mudança imediata, sem recarregar a página.
- Persistência em `localStorage`, mantida após atualizar a página, navegar e entrar/sair da conta.
- Nenhum mecanismo duplicado: um único gerenciador centralizado de tema.
- Sem flash do tema errado durante o carregamento inicial.

## Identidade visual

A paleta de marca (navy/teal) é preservada nos dois temas, adaptada ao fundo de cada um. Tokens de cor continuam sendo a única fonte de cores; nenhum componente usa cor literal fora dos tokens.

Tema claro (referência da identidade, já implementada em `:root`):
- Fundos claros, superfícies brancas ou suaves, textos escuros.

Tema escuro (novos tokens, aplicados via atributo `data-tema="escuro"` no elemento raiz):
- Fundos escuros confortáveis, sem preto puro indiscriminado.
- Superfícies e cards em tons diferenciados do fundo.
- Textos claros com contraste adequado (WCAG AA, texto ≥ 4,5:1).
- Cores de destaque adaptadas ao fundo escuro (teal mais claro sobre escuro).
- Estados de sucesso, aviso, erro e informação continuam distinguíveis.

## Arquitetura

### Gerenciador centralizado de tema

`src/frontend/src/shared/tema.ts` exporta:
- `useTema()` — hook React que retorna `{ tema, alternarTema, montado }`. `tema` é `"claro"` | `"escuro"`, iniciado em `"claro"` quando nada está salvo. Lê e grava `localStorage` (chave `mc-tema`), sincroniza abas via evento `storage`, e aplica o atributo `data-tema` em `document.documentElement`.
- `lerTemaSalvo()` e `salvarTema(tema)` — utilitários puros sobre `localStorage`.

### CSS

`src/frontend/src/estilos.css`:
- `:root` mantém os tokens claros (padrão).
- O bloco `@media (prefers-color-scheme: dark)` que sobregrava tokens é substituído por `[data-tema="escuro"]` (e `[data-tema="claro"]` quando explícito), de modo que a escolha do usuário — e não o sistema — determina o tema.
- `color-scheme` é definido no elemento raiz de acordo com o tema ativo para controles nativos do navegador.
- Todos os componentes existentes continuam usando os mesmos tokens; nenhuma cor literal é introduzida.

### Controle de alternância

`src/frontend/src/shared/ui/BotaoTema.tsx`:
- Botão `<button>` nativo (operável por teclado), com `aria-label` ("Alternar para o tema escuro" / "Alternar para o tema claro") e `aria-pressed` refletindo o tema atual.
- Ícone de sol (tema claro ativo → oferece escuro) ou lua (tema escuro ativo → oferece claro), via componente `Icone` existente (novos nomes de ícone `sol` e `lua` adicionados a `Icone.tsx`).
- Texto visível alternativo ("Claro" / "Escuro") para clareza.

### Onde aparece

- `PublicoLayout.tsx` (navegação pública / Landing): ao lado das ações de entrar/criar conta.
- `Layout.tsx` (ambiente autenticado): ao lado do nome do usuário e do botão Sair.
- Assim o controle atinge visitante, paciente, profissional, recepção e administrador.

### Prevenção de flash

Um script inline no `<head>` de `index.html` lê `localStorage` antes de o React hidratar e define `data-tema` no `<html>` imediatamente, evitando o flash do tema errado.

### Escopo de fora

- Alterações no backend, banco de dados ou autenticação.
- Novas dependências npm.
- Páginas de "configurações" ou perfil de usuário (não existem hoje; fora do escopo).
- Qualquer coisa listada em "Fora do escopo" da SPEC de landing (2026-11-27).

## Critérios de aceitação (cada um vira pelo menos um teste)

1. Primeira abertura sem preferência salva inicia no tema claro.
2. Alternância para tema escuro (controle clicável muda o tema imediatamente).
3. Alternância de volta para tema claro.
4. Persistência após atualizar a aplicação (recarregar a página mantém o tema).
5. Persistência entre navegação pública e autenticada (mesma preferência em `/` e em rotas autenticadas).
6. Funcionamento para diferentes perfis (controle aparece e funciona para paciente, profissional, recepção, admin e visitante).
7. Controle acessível por teclado e leitores de tela (botão focável, `aria-label`, `aria-pressed`, ícone com rótulo).
8. Logout não apaga a preferência visual (sair e entrar mantém o tema).
9. Componentes compartilhados respeitam ambos os temas (cartão, modal, alerta, tabela, badge, input, botão usam tokens em claro e escuro).

Regressão: suítes completas de frontend verdes; `npm run build` passa.

## Fora do escopo

- Alterar regras de negócio, autenticação, permissões ou endpoints.
- Alterar o backend ou o banco de dados.
- Introduzir dependências desnecessárias.
- Criar PLAN ou TASKS.
- Commit da implementação nem push (apenas a SPEC entra em commit agora).