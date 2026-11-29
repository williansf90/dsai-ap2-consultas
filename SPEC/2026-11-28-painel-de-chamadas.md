# Painel de Chamadas da Recepção — MVP (2026-11-28)

Geração de senha de atendimento no check-in e painel de TV com as chamadas feitas pelo
profissional (senha → sala), sem expor dados pessoais de pacientes. Complementa
`SPEC/2026-09-30-check-in-e-atendimento.md` (o check-in passa a gerar senha e o "chamar"
passa a alimentar o painel), `SPEC/2026-11-28-gestao-de-salas-e-recursos.md` (a sala é
exibida como destino) e `SPEC/2026-11-28-trilha-de-auditoria.md` (novo evento auditado).

## 1. Objetivo

Transformar o fluxo de chamada do paciente em um painel coletivo: no check-in o paciente
recebe uma senha; quando o profissional chama, a senha e a sala aparecem em destaque num
painel de TV da recepção, com histórico recente, sem exibir nomes ou dados pessoais.

## 2. Escopo

### Dentro do escopo

- Geração de senha numérica no check-in, única por unidade e dia, exibida em
  "Minhas consultas".
- Registro de cada chamada do profissional (consulta, unidade, sala, senha, responsável e
  horário), com histórico preservado e auditoria na mesma transação.
- Endpoint de leitura do painel: chamadas recentes da unidade com senha, sala, horário e
  situação; filtros por unidade e data.
- Página `/painel-chamadas` (TV/monitor): senha em destaque, sala, horário, últimas
  chamadas, atualização a cada 5 s, indicador de conexão/atualização, alerta sonoro
  opcional, tela cheia e estado vazio.
- Menu para admin e recepção; demais perfis sem acesso.

### Fora do escopo (sem alterar specs históricas)

- Voz sintetizada ("senha 001, sala 2"), múltiplas filas/guias por sala, chamada por
  recepção, recall manual do profissional, retenção/expurgo de chamadas antigas,
  totem de auto check-in, preferência de senha por convênio/prioridade.

## 3. Modelo de dados

Novas tabelas (migração Alembic com downgrade):

`senhas_atendimento` — senha gerada no check-in (1:1 com a consulta):

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | |
| `consulta_id` | FK `consultas.id` ON DELETE CASCADE | UNIQUE (`uq_senhas_atendimento_consulta`) |
| `unidade_id` | FK `unidades.id` ON DELETE RESTRICT | |
| `dia` | date | data local da consulta |
| `senha` | string(10) | numérica sequencial, ex.: "001" |
| `criado_em` | timestamp com fuso | `now()` do banco |

UNIQUE `(unidade_id, dia, senha)` — `uq_senhas_atendimento_unidade_dia`: rede de segurança
no banco para a unicidade por unidade/dia.

`chamadas_painel` — histórico das chamadas (append-only):

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | |
| `consulta_id` | FK `consultas.id` ON DELETE CASCADE, indexado | uma chamada pode ser registrada por consulta; histórico nunca é apagado |
| `unidade_id` | FK `unidades.id` ON DELETE RESTRICT, indexado | |
| `sala_id` | FK `salas.id` ON DELETE SET NULL, nullable | sala da consulta no momento da chamada |
| `senha` | string(10) | snapshot da senha da consulta na chamada |
| `chamado_por_id` | FK `usuarios.id` ON DELETE RESTRICT | responsável pela chamada (profissional) |
| `chamado_em` | timestamp com fuso | `now()` do banco; índice `(unidade_id, chamado_em)` |

Nenhuma tabela guarda nome, telefone, documento ou dado clínico.

## 4. Regras de negócio

### Senha de atendimento (RN1)

- **RN1.1** — O check-in gera a senha na **mesma transação**: se o check-in falhar, a
  senha não persiste.
- **RN1.2** — A senha é numérica sequencial de 3 dígitos ("001"…"999"), reiniciada a cada
  dia por unidade, única por unidade/dia; nunca usa IDs internos nem dados pessoais.
- **RN1.3** — Geração segura em concorrência: cálculo do próximo número sob o lock
  `FOR UPDATE` da linha da **unidade** (ordem de locks do projeto: consulta → profissional
  → unidade; aqui, consulta → unidade) + índice único parcial como rede de segurança.
- **RN1.4** — Acima de 999 senhas no dia, o check-in devolve 422 com mensagem clara.
- **RN1.5** — O paciente vê a própria senha em "Minhas consultas" após o check-in
  (`senha_atendimento` em `ConsultaOut`); nenhum outro perfil vê senha de consulta alheia
  fora do painel coletivo.

### Chamadas (RN2)

- **RN2.1** — Quando o profissional chama o paciente (`POST /consultas/{id}/chamar`), o
  sistema registra a chamada na **mesma transação**: consulta, unidade, sala, senha,
  responsável e horário.
- **RN2.2** — Histórico preservado: cada chamada gera um registro novo e nenhum registro
  é apagado ou sobrescrito; o painel apenas destaca a chamada mais recente.
- **RN2.3** — Consulta sem senha (legado anterior à funcionalidade) tem a senha gerada no
  momento da chamada, sob o mesmo protocolo do RN1.3.
- **RN2.4** — A chamada é auditada na trilha existente: ação `consulta.chamar`,
  entidade `consulta`, unidade da consulta, com `detalhes` contendo senha, sala e horário.

### Painel (RN3)

- **RN3.1** — O painel retorna as chamadas do dia da unidade cujas consultas ainda estão
  em estado ativo (`marcada`, `confirmada`, `em_atendimento`); consultas realizadas,
  canceladas ou com falta desaparecem do painel (não são "chamadas atuais").
- **RN3.2** — Cada item contém somente: senha, sala (nome e código, ou nula), horário da
  chamada e situação da consulta. Nenhum nome, telefone, documento ou dado clínico.
- **RN3.3** — Uma chamada por consulta: em caso de múltiplas, vale a mais recente.
- **RN3.4** — Filtros: `unidade_id` (obrigatório) e `data` (padrão: hoje, fuso local).

### Segurança (RN4)

- **RN4.1** — Admin consulta qualquer unidade; recepção somente as vinculadas; filtrar
  por unidade não vinculada devolve 403 — o backend nunca confia em `unidade_id` vindo do
  cliente para autorizar (mesmo padrão de auditoria e salas).
- **RN4.2** — Profissional e paciente não acessam o painel coletivo (403); paciente vê
  apenas a própria senha em "Minhas consultas".

## 5. API

| Método | Rota | Perfil | Descrição |
|---|---|---|---|
| GET | `/api/painel-chamadas?unidade_id=&data=` | admin, recepção | chamadas recentes do dia da unidade, da mais recente para a mais antiga |

`ConsultaOut` ganha o campo opcional `senha_atendimento: str | null`.

Resposta do painel: lista de `{senha, sala: {nome, codigo} | null, chamado_em, status}`.

## 6. Frontend

- Rota `/painel-chamadas` protegida para admin e recepção (menu dos dois perfis; demais
  perfis sem alteração de menu).
- Layout de TV: senha da chamada mais recente em destaque, nome da sala, horário da
  chamada, lista das últimas chamadas, estado vazio ("Nenhuma chamada recente.").
- Atualização automática a cada 5 s com indicador de "atualizado às HH:MM:SS" e estado de
  conexão (aviso quando a última atualização falha).
- Controles: unidade (admin escolhe; recepção restrita às vinculadas), data, alerta sonoro
  liga/desliga (Web Audio, sem dependências novas) e tela cheia.
- Mantém a identidade visual, acessibilidade e responsividade do projeto.

## 7. Critérios de aceitação

Cada critério vira pelo menos um teste (backend pytest em PostgreSQL temporário; frontend
Vitest + Testing Library).

1. Check-in gera senha única por unidade/dia (sequencial, reinicia no dia seguinte e por
   unidade) e ela aparece em "Minhas consultas" do paciente.
2. Dois check-ins simultâneos na mesma unidade geram senhas diferentes (threads).
3. Chamar registra a chamada com consulta, unidade, sala, senha, responsável e horário,
   na mesma transação, com auditoria `consulta.chamar`.
4. Chamadas repetidas preservam o histórico; o painel mostra a mais recente por consulta.
5. Painel não expõe dados pessoais (nenhum nome de paciente na resposta) e omite consultas
   realizadas/canceladas/faltantes.
6. Isolamento por unidade: recepção sem vínculo recebe 403; admin vê qualquer unidade;
   profissional e paciente recebem 403.
7. Frontend renderiza chamadas (senha, sala, horário), atualiza a cada 5 s, mostra estado
   vazio e erro, alterna alerta sonoro e respeita o filtro de unidade.
8. Migração aplica do zero e reverte; suítes completas e build de produção passam.
