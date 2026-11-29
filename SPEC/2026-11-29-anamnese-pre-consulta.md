# Anamnese Digital Pré-Consulta — MVP (2026-11-29)

Questionário clínico autodeclarado pelo paciente, vinculado à consulta, preenchido antes do
atendimento e revisado pelo profissional responsável. Complementa (sem alterar)
`SPEC/2026-11-29-prontuario-eletronico.md` (política de visibilidade reutilizada),
`SPEC/2026-11-28-trilha-de-auditoria.md` (novos eventos auditados) e
`SPEC/2026-09-30-check-in-e-atendimento.md` (anotações clínicas permanecem separadas).

## 1. Objetivo

Permitir que o paciente registre, antes da consulta, a queixa principal, sintomas, alergias,
medicamentos, doenças, cirurgias, histórico familiar e hábitos de saúde, em rascunho ou
submetido, com histórico imutável por versões; e que o profissional responsável visualize as
respostas submetidas e marque a revisão — sem misturar declarações do paciente com as
anotações clínicas do atendimento.

## 2. Escopo

### Incluído

- Questionário com 8 campos textuais (respostas objetivas via opções rápidas na interface;
  texto livre em todos os campos).
- Uma anamnese por consulta, vinculada ao paciente da própria consulta (nunca por
  `paciente_id` vindo do cliente).
- Rascunho editável, submissão irreversível, correção por nova versão com histórico completo.
- Visualização pelo profissional (responsável ou mesma especialidade, pela política do
  prontuário) e revisão pelo profissional responsável.
- Indicador de anamnese na agenda do profissional, nas consultas do paciente (Minhas
  Consultas) e no prontuário (consultas próprias do profissional).
- Eventos de auditoria sem conteúdo clínico.

### Fora do escopo (ficam para evolução, sem alterar specs históricas)

- Questionários por especialidade ou configuráveis; anexos, escalas ou campos numéricos
  estruturados (CID, exames, prescrição).
- Consentimento formal LGPD, exportação e retenção/expurgo.
- Correção de anamnese depois do atendimento (a anamnese é pré-consulta; após
  `em_atendimento`/`realizada`/`faltou` ela é somente leitura).
- Acesso da recepção/admin a qualquer conteúdo da anamnese (neste MVP, não acessam).
- Deleção de versões por qualquer perfil.

## 3. Questionário

Campos de `respostas` (JSONB), todos texto livre; opções rápidas objetivas ("Nenhuma",
"Não sei informar") são oferecidas pela interface e preenchem o texto:

| Campo | Conteúdo | Máx. | Obrigatório ao submeter |
|---|---|---|---|
| `queixa_principal` | Queixa principal e motivo da consulta | 1000 | sim (não vazia) |
| `sintomas` | Sintomas relatados | 2000 | não |
| `alergias` | Alergias conhecidas | 1000 | não |
| `medicamentos` | Medicamentos em uso | 1000 | não |
| `doencas` | Doenças e condições preexistentes | 2000 | não |
| `cirurgias` | Cirurgias e procedimentos anteriores | 1000 | não |
| `historico_familiar` | Histórico familiar relevante | 1000 | não |
| `habitos` | Hábitos de saúde e observações | 2000 | não |

**Indicador de preenchimento**: percentual de campos com conteúdo (texto não vazio após
`strip`), de 0 a 100, calculado pelo backend (mesma fórmula na interface).

## 4. Modelo de dados

Tabela `anamneses` (migração Alembic com downgrade): **uma linha por versão**; a versão
submetida nunca é alterada.

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | identifica a versão |
| `consulta_id` | FK `consultas.id` ON DELETE CASCADE, indexada | vínculo com a consulta |
| `versao` | integer, default 1 | CHECK `versao >= 1`; UNIQUE `(consulta_id, versao)` |
| `status` | string | CHECK `IN ('rascunho','submetida')` |
| `respostas` | JSONB | os 8 campos da seção 3; CHECK `jsonb_typeof(respostas) = 'object'` |
| `respondido_por_id` | FK `usuarios.id` | sempre o paciente da consulta (sessão) |
| `criado_em` | timestamp com fuso | `now()` do banco |
| `atualizado_em` | timestamp com fuso, nullable | última edição do rascunho |
| `submetida_em` | timestamp com fuso, nullable | momento da submissão |
| `revisada_em` | timestamp com fuso, nullable | momento da revisão |
| `revisada_por_id` | FK `usuarios.id` ON DELETE SET NULL, nullable | profissional que revisou |

Índice único parcial `uq_anamneses_consulta_rascunho` em `consulta_id WHERE
status = 'rascunho'`: no máximo um rascunho por consulta (rede de segurança no banco; o
código também trata como 409).

## 5. Regras de negócio

- **RN1 — Identificação pela sessão.** O paciente é identificado exclusivamente pela sessão
  autenticada; nenhum `paciente_id` vindo do cliente define propriedade. Consulta de outro
  paciente é indistinguível de inexistente (404).
- **RN2 — Uma anamnese por consulta.** Criar quando já existe → 409. `respondido_por_id`
  é sempre o `paciente_id` da consulta.
- **RN3 — Janela de preenchimento.** Escritas (criar, editar rascunho, submeter, nova
  versão) só com a consulta em `marcada` ou `confirmada`. Consulta cancelada
  (`cancelada_paciente`/`cancelada_clinica`) → 422 "A consulta foi cancelada."; demais
  status (`em_atendimento`, `realizada`, `faltou`) → 422 "A anamnese só pode ser
  preenchida antes do atendimento." Leitura é permitida em qualquer status.
- **RN4 — Rascunho.** Criado por `POST` (ou como nova versão de correção), editável pelo
  paciente; `atualizado_em` a cada edição.
- **RN5 — Submissão irreversível.** `submeter` exige `queixa_principal` não vazia; grava
  `submetida_em`, muda `status` para `submetida` e congela as respostas: nenhum endpoint
  altera versão submetida.
- **RN6 — Correção por nova versão.** Só sobre a versão submetida mais recente: cria nova
  linha com `versao = versao_atual + 1`, `status = 'rascunho'`, cópia das respostas da
  anterior (o paciente edita o que mudou) e auditoria `anamnese.corrigir`. A versão
  anterior permanece intacta; submissões antigas nunca são sobrescritas ou excluídas.
- **RN7 — Autodeclarado e separado.** O conteúdo da anamnese é sempre informação
  autodeclarada pelo paciente (a interface e a API deixam isso claro). Nada é gravado na
  anotação clínica (`consultas.anotacao`) e nenhum endpoint de anamnese lê ou altera
  anotações; a avaliação clínica do profissional continua em `/consultas/{id}/finalizar`.
- **RN8 — Revisão.** Só o profissional responsável (usuário de `consulta.profissional`)
  marca como revisada, sobre a versão submetida mais recente; grava `revisada_em` e
  `revisada_por_id`. Revisar não altera respostas. Cada nova versão submetida volta a
  ficar não revisada.
- **RN9 — Profissional não altera respostas.** Nenhuma rota permite ao profissional criar,
  editar ou submeter respostas; apenas ler e revisar.
- **RN10 — Perfis.** Sem autenticação → 401. Recepção e admin → 403 em todos os endpoints
  do módulo e não recebem indicador de anamnese nas listagens. Paciente fora da própria
  consulta → 404; profissional sem autorização (RN11) → 403.
- **RN11 — Visibilidade profissional.** Reutiliza `anotacao_autorizada()` do módulo de
  atendimento: responsável da consulta ou profissional que compartilha ao menos uma
  especialidade. O profissional vê **somente versões submetidas**; rascunho nunca é
  exposto (se nada foi submetido, o GET devolve 404 e o indicador nas listagens é nulo).
- **RN12 — Integridade transacional.** Criação, edição, submissão, nova versão e revisão
  gravam a auditoria na mesma transação; falha → rollback completo (sem escrita parcial e
  sem registro de auditoria). Concorrência: o lock `FOR UPDATE` na linha da consulta
  (`obter_para_transicao`) serializa criação e correção.
- **RN13 — Auditoria sem conteúdo clínico.** Detalhes contêm apenas
  `{consulta_id, paciente_id, profissional_id, versao}`. Nunca textos de respostas.

## 6. Backend — módulo `anamnese`

Estrutura padrão: `app/anamnese/{models,schemas,service,router}.py`.

### `POST /api/anamneses` — paciente
Cria o rascunho da consulta própria: `{consulta_id, respostas}`. 404 se a consulta não é do
paciente; 409 se já existe anamnese; 422 fora da janela (RN3). Resposta 201: a anamnese.

### `GET /api/anamneses/consulta/{consulta_id}` — paciente ou profissional
Paciente: somente a própria consulta (404 caso contrário); vê todas as versões, inclusive o
rascunho atual. Profissional: somente com autorização (RN11; 403 caso contrário); vê apenas
versões submetidas; sem versão submetida → 404. Cada GET de profissional audita
`anamnese.consultar`.

Resposta:
```
{
  "consulta_id", "versao_atual", "status", "preenchimento",
  "pode_editar", "pode_submeter", "pode_corrigir",
  "revisada_em", "revisada_por": { "id", "nome" } | null,
  "versoes": [
    { "id", "versao", "status", "respostas": { 8 campos },
      "respondido_por": { "id", "nome" }, "criado_em", "atualizado_em", "submetida_em" }
  ]
}
```

### `PUT /api/anamneses/{anamnese_id}` — paciente
Edita o rascunho próprio: `{respostas}`. 404 se não existe/é de outro paciente; 422 se a
versão não é rascunho ou fora da janela. Não audita (edição de rascunho não é evento).

### `POST /api/anamneses/{anamnese_id}/submeter` — paciente
Submete o rascunho próprio (RN5). 422 se não é rascunho, sem `queixa_principal` ou fora da
janela. Audita `anamnese.submeter`.

### `POST /api/anamneses/{anamnese_id}/versao` — paciente
Nova versão de correção (RN6) sobre a versão submetida mais recente. 422 se a versão não é
a submetida mais recente ou fora da janela. Audita `anamnese.corrigir`.

### `POST /api/anamneses/{anamnese_id}/revisar` — profissional
Marca como revisada (RN8). 403 se não é o responsável da consulta; 422 se a versão não é a
submetida mais recente. Audita `anamnese.revisar`.

### Indicador nas listagens
`com_permissoes()` (consultas) e os itens do prontuário passam a expor
`anamnese: {status, versao, preenchimento, revisada} | null`:
- paciente da consulta: estado completo (inclusive rascunho);
- profissional responsável da consulta: somente quando há versão submetida (`submetida`,
  versão, preenchimento, revisada); rascunho apenas → `null`;
- prontuário: somente consultas do próprio profissional (nunca de colegas de
  especialidade);
- recepção e admin: sempre `null`.

## 7. Auditoria (integração)

Novos eventos na trilha existente (sem alterar a spec de auditoria):

| Operação | Ação registrada | Entidade | Unidade relacionada | Responsável |
|---|---|---|---|---|
| Criar anamnese (rascunho) | `anamnese.criar` | `anamnese` | unidade da consulta | paciente |
| Submeter anamnese | `anamnese.submeter` | `anamnese` | unidade da consulta | paciente |
| Corrigir (nova versão) | `anamnese.corrigir` | `anamnese` | unidade da consulta | paciente |
| Marcar como revisada | `anamnese.revisar` | `anamnese` | unidade da consulta | profissional |
| Acesso profissional ao conteúdo | `anamnese.consultar` | `anamnese` | unidade da consulta | profissional |

`detalhes` sempre `{consulta_id, paciente_id, profissional_id, versao}` (sem `respostas`).
A tela de Auditoria ganha os rótulos dos novos eventos e da entidade `anamnese`.

## 8. Frontend

### Paciente — `/minhas-consultas/:id/anamnese` (perfil paciente)

- Botão por consulta em Minhas Consultas: "Preencher anamnese" (sem anamnese),
  "Continuar anamnese" (rascunho) ou "Ver anamnese" (submetida), para consultas em
  `marcada`/`confirmada`; para as demais, "Ver anamnese" quando existir.
- Formulário em seções (uma por campo da seção 3), com labels, limites de caracteres,
  opções rápidas objetivas ("Nenhuma", "Não sei informar") em alergias e hábitos.
- Indicador de preenchimento (mesma fórmula do backend) visível durante o preenchimento.
- Ações: "Salvar rascunho", "Submeter respostas" (com confirmação de irreversibilidade),
  "Corrigir (nova versão)" quando submetida e dentro da janela; visualização somente
  leitura com o histórico de versões (data, status e quem respondeu).
- Estados de carregamento, erro, vazio e de leitura; responsivo e acessível.

### Profissional — `/profissional/consultas/:consultaId/anamnese` (perfil profissional)

- Agenda profissional: indicador por consulta ("Anamnese pendente" / "Anamnese preenchida"
  / "Revisada") com link "Ver anamnese" quando preenchida; prontuário: mesmo indicador e
  link nas consultas do próprio profissional.
- Visualização organizada por seções com aviso visível: "Informações autodeclaradas pelo
  paciente" (sem edição).
- Identificação da versão, de quem respondeu e quando; data e responsável da revisão.
- Botão "Marcar como revisada" somente para o responsável e quando há versão submetida não
  revisada; sem alterar respostas nem anotações clínicas.
- Estados de carregamento, erro, vazio e acesso negado.

Design system atual, responsividade e acessibilidade (labels, `role="alert"`, `role="status"`).

## 9. Critérios de aceitação

1. Paciente cria rascunho da própria consulta; consulta de terceiro → 404; duplicidade →
   409; consulta cancelada → 422. `respondido_por_id` é sempre o paciente da consulta.
2. Rascunho é editável e a submissão exige `queixa_principal`; submetida congela as
   respostas (nenhum endpoint as altera).
3. Correção cria nova versão com cópia das respostas e preserva a anterior intacta; cada
   versão registra quem respondeu e quando.
4. Paciente vê apenas as próprias anamneses; profissional responsável e de mesma
   especialidade veem somente versões submetidas; profissional sem autorização → 403;
   recepção e admin → 403; sem autenticação → 401.
5. Rascunho nunca é exposto ao profissional (GET 404; indicador nulo nas listagens).
6. Somente o profissional responsável marca como revisada; ficam registrados responsável e
   data; nova versão submetida volta a ficar não revisada.
7. Nenhum endpoint altera `consultas.anotacao` ou lê anotações clínicas; respostas e
   anotações permanecem separadas.
8. Eventos `anamnese.criar`, `anamnese.submeter`, `anamnese.corrigir`, `anamnese.revisar`
   e `anamnese.consultar` são registrados na trilha existente, na mesma transação, com
   detalhes sem conteúdo clínico; falha → rollback sem registro parcial.
9. A migração Alembic cria a tabela com constraints (único por `(consulta_id, versao)`,
   rascunho único por consulta, check de status/versão/JSONB) e o downgrade a remove.
10. Indicador de anamnese aparece em Minhas Consultas, agenda profissional e prontuário
    (somente consultas do próprio profissional); recepção/admin nunca o recebem.
11. A página do paciente tem formulário por seções, indicador de preenchimento, salvar
    rascunho, submeter, correção por nova versão e histórico; a do profissional tem
    visualização por seções com aviso de autodeclarado, indicador, revisão e estados de
    carregamento/erro/vazio.

Critérios 1–9: testes de backend (incluindo migração e auditoria). Critérios 10–11: testes
de frontend.
