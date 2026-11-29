# Gestão de Agendamentos Recorrentes e Séries de Consultas — MVP (2026-11-29)

Criação de uma sequência de consultas para um paciente, com periodicidade definida, gerenciando a série como um conjunto sem perder a individualidade de cada consulta. Complementa `SPEC/2026-09-30-agendamento.md` (consulta existente reutilizada), `SPEC/2026-11-28-gestao-de-salas-e-resursos.md` (salas e alocação), `SPEC/2026-11-28-trilha-de-auditoria.md` (eventos auditados) e `SPEC/2026-11-28-lembretes-e-confirmacao.md` (notificações e lembretes).

## 1. Contexto e justificativa

Pacientes em acompanhamento (fisioterapia, psicoterapia, consultas de retorno) precisam de várias sessões em intervalos regulares. Hoje o agendamento é unitário: a recepção marca uma consulta por vez. Não há como criar uma série de consultas periódicas de uma só vez, validar conflitos em lote nem gerenciar o conjunto como uma unidade. Esta funcionalidade preenche essa lacuna.

## 2. Objetivo e resultados esperados

Permitir que a clínica crie uma sequência de consultas para um paciente, com periodicidade (diária, semanal, quinzenal ou mensal), horário e duração fixos, durante uma quantidade de sessões ou até uma data final. Cada consulta da série é uma consulta individual completa (entidade `Consulta` existente), identificada como pertencente à série. A série pode ser visualizada, editada e cancelada como um todo ou ocorrência por ocorrência, sem sobrescrever consultas já realizadas.

## 3. Escopo funcional do MVP

### Dentro do escopo

- Criação de série recorrente com validação integral de todas as ocorrências (todas ou nada).
- Listagem de séries com filtros (paciente, profissional, status, período).
- Detalhe da série com todas as ocorrências e status de cada uma.
- Edição de uma única ocorrência.
- Edição desta e das próximas ocorrências (propagação para o futuro).
- Edição de toda a série (sem sobrescrever consultas realizadas).
- Cancelamento de uma ocorrência.
- Cancelamento desta e das próximas.
- Cancelamento de toda a série.
- Encerramento de série (ativa = false; não gera mais ocorrências).
- Identificação visual de consultas recorrentes no calendário.
- Integração com salas, recursos, notificações, lembretes, check-in, PEP e auditoria.
- Endpoints compatíveis com os padrões existentes (schemas, paginação, tratamento de erros).

### Fora do escopo (ficam para versões futuras)

- Personalização de periodicidade além de diária/semanal/quinzenal/mensal.
- Reagendamento automático de ocorrências perdidas.
- Mesma ocorrência em múltiplos profissionais.
- Sincronização com calendário externo (Google Calendar, Outlook).
- Lista de espera para ocorrências conflitantes (a série inteira é rejeitada ou aceita).
- Criação parcial de série (algumas ocorrências sim, outras não).

## 4. Perfis de usuário e permissões

| Ação | admin | recepção | profissional | paciente |
|---|---|---|---|---|
| Criar série | ✅ (todas unidades) | ✅ (vinculadas) | ✅ (vinculadas, próprio) | — |
| Listar séries | ✅ todas | ✅ vinculadas | ✅ vinculadas | ✅ próprias |
| Ver série e ocorrências | ✅ | ✅ vinculadas | ✅ vinculadas | ✅ próprias |
| Editar série / ocorrências | ✅ | ✅ vinculadas | ✅ vinculadas | — |
| Cancelar série / ocorrências | ✅ | ✅ vinculadas | ✅ vinculadas | — |
| Encerrar série | ✅ | ✅ vinculadas | ✅ vinculadas | — |

- Recepção e profissional só acessam unidades vinculadas (`recepcao_unidade` / `profissional_unidade`).
- Paciente vê apenas suas próprias séries (como paciente das consultas).
- `unidade_id` é sempre derivado do backend a partir da sessão autenticada; nunca confiado do frontend.

## 5. Fluxos de utilização

### Fluxo da clínica (admin/recepção/profissional)

1. O usuário escolhe paciente, profissional, unidade, tipo de consulta, sala (quando aplicável), data/horário inicial, duração, periodicidade e condição de encerramento (quantidade de sessões ou data final).
2. O sistema calcula todas as ocorrências, valida disponibilidade do profissional, unidade, sala e recursos, e detecta conflitos.
3. Se houver conflito em qualquer ocorrência, a série inteira é rejeitada (rollback) e os conflitos são listados com datas e motivos.
4. Se não houver conflito, todas as consultas são criadas na mesma transação, cada uma com `serie_id` apontando para a série.
5. O usuário pode então visualizar a série, editar/cancelar ocorrências individuais ou gerenciar a série como um todo.

### Fluxo do paciente

O paciente não cria séries. Ele vê suas consultas (incluindo as de séries) nas "Minhas Consultas" e no calendário, como hoje.

## 6. Regras de negócio

### RN1 — Configuração da série

- Paciente, profissional, unidade, tipo de consulta são obrigatórios.
- Sala e recursos são opcionais (quando a unidade tem salas cadastradas).
- Data inicial, horário e duração são obrigatórios.
- Periodicidade: `diaria`, `semanal`, `quinzenal` ou `mensal`.
- Para `semanal` e `quinzenal`, dias da semana são obrigatórios (um ou mais).
- Pelo menos uma condição de encerramento: `quantidade_sessoes` ou `data_final`.
- Se ambas forem informadas, a série encerra na que ocorrer primeiro.

### RN2 — Cálculo de ocorrências

- As ocorrências são calculadas a partir da data inicial, aplicando a periodicidade.
- O horário e a duração são preservados em todas as ocorrências (fuso `America/Sao_Paulo`).
- Não são geradas datas inválidas (ex.: 31 de fevereiro).
- Mensal: se o dia inicial não existir em um mês (ex.: dia 31 em fevereiro), usa-se o último dia daquele mês.
- O cálculo respeita feriados e bloqueios do profissional/unidade como conflitos (veja RN5).

### RN3 — Criação integral (tudo ou nada)

- Todas as ocorrências são validadas antes de qualquer persistência.
- Se alguma ocorrência tiver conflito, nenhuma consulta é persistida (rollback completo).
- Os conflitos são apresentados com data, horário e motivo (profissional ocupado, sala indisponível, feriado, bloqueio).
- Não há criação parcial de série.

### RN4 — Estados e transições da série

| Estado | Significado | Transições |
|---|---|---|
| `ativa` | Série em vigor, ocorrências geradas | → `encerrada` |
| `encerrada` | Série finalizada, não gera mais ocorrências | final |

### RN5 — Validação de conflitos (por ocorrência)

- Profissional disponível no horário (grade + bloqueios + consultas ativas).
- Unidade funcionando naquele dia/horário.
- Sala disponível (quando informada).
- Não sobreposição com outras consultas ativas do mesmo profissional.
- Feriados da unidade.
- Conflitos são reportados por ocorrência com data e motivo.

### RN6 — Gestão de ocorrências

- Edição de uma única ocorrência: modifica apenas aquela consulta (não afeta a série nem outras ocorrências).
- Edição desta e das próximas: altera configurações futuras; consultas já realizadas (`realizada`, `cancelada_*`, `faltou`) não são alteradas.
- Edição de toda a série: altera todas as ocorrências futuras não realizadas.
- Cancelamento de ocorrência: status → `cancelada_clinica` (ou `cancelada_paciente` se for o paciente, respeitando a antecedência de 24h).
- Cancelamento de toda a série: cancela todas as ocorrências futuras ativas.
- Encerramento de série: `ativa = false`; ocorrências já criadas permanecem.

### RN7 — Proteção de consultas realizadas

- Nenhuma alteração de série ou ocorrência sobrescreve consulta com status `realizada`, `em_atendimento`, `cancelada_paciente`, `cancelada_clinica` ou `faltou`.
- Estas consultas permanecem com seus dados originais (prontuário, pagamento, avaliação).

### RN8 — Isolamento por unidade

- Admin: todas as unidades.
- Recepção: apenas unidades vinculadas.
- Profissional: apenas unidades vinculadas (via `profissional_unidade`).
- Paciente: apenas suas próprias consultas/séries.
- O backend nunca confia em `unidade_id` enviado pelo frontend.

### RN9 — Integração com notificações e lembretes

- Cada consulta gerada recebe notificação `consulta_marcada` (paciente).
- Lembretes automáticos são criados para cada consulta (mesmo fluxo de consultas unitárias).
- Não há notificação duplicada em operações de edição/lote: apenas as ocorrências efetivamente alteradas são notificadas.

### RN10 — Auditoria

- Eventos auditados na mesma transação: `serie.criar`, `serie.editar`, `serie.cancelar`, `serie.encerrar`, `ocorrencia.editar`, `ocorrencia.cancelar`.
- Detalhes objetivos (ids, datas, status), sem dados clínicos sensíveis.

## 7. Estados e transições das ocorrências (consultas)

As ocorrências usam os mesmos estados de `Consulta` (`marcada`, `confirmada`, `em_atendimento`, `realizada`, `cancelada_paciente`, `cancelada_clinica`, `faltou`). As transições seguem as mesmas regras da spec de agendamento (`TRANSICOES` em `app/agendamento/service.py`).

## 8. Modelo de dados

### Nova tabela `series_recorrentes`

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | identificador da série |
| `paciente_id` | FK `usuarios.id`, indexada | paciente da série |
| `profissional_id` | FK `profissionais.id`, indexada | profissional da série |
| `unidade_id` | FK `unidades.id`, indexada | unidade da série |
| `tipo_consulta_id` | FK `tipos_consulta.id` | tipo de consulta |
| `sala_id` | FK `salas.id`, ON DELETE SET NULL, nullable | sala alocada (quando há salas na unidade) |
| `data_inicial` | date | primeira consulta da série |
| `data_final` | date, nullable | data final da série (condição de encerramento) |
| `quantidade_sessoes` | integer, nullable | quantidade de sessões (condição de encerramento) |
| `periodicidade` | string(20) | CHECK `IN ('diaria','semanal','quinzenal','mensal')` |
| `dias_semana` | ARRAY(Integer), nullable | dias da semana (0=seg … 6=dom) para semanal/quinzenal |
| `horario` | time | horário de todas as ocorrências |
| `duracao_min` | integer | duração em minutos (do tipo de consulta) |
| `observacao` | text, nullable | observações da série |
| `ativa` | boolean | default true; false = encerrada |
| `criado_por_id` | FK `usuarios.id` | usuário que criou a série |
| `criado_em` | timestamp com fuso | `now()` do banco |
| `atualizado_em` | timestamp com fuso | `now()` do banco |

### Alteração em `consultas`

| Coluna | Tipo | Observações |
|---|---|---|
| `serie_id` | FK `series_recorrentes.id`, nullable, indexada | consulta pertence a uma série (nula para consultas avulsas) |

### Índices e constraints

- `ix_series_recorrentes_paciente_id`, `ix_series_recorrentes_profissional_id`, `ix_series_recorrentes_unidade_id`, `ix_series_recorrentes_ativa`
- `ix_consultas_serie_id` em `consultas(serie_id)`
- Check: pelo menos uma de `data_final` ou `quantidade_sessoes` não nula
- Check: `quantidade_sessoes >= 1` quando informada
- Check: `dias_semana` não vazia quando `periodicidade IN ('semanal','quinzenal')`

## 9. Relacionamentos e integridade referencial

- `series_recorrentes.paciente_id` → `usuarios.id` (perfil paciente)
- `series_recorrentes.profissional_id` → `profissionais.id`
- `series_recorrentes.unidade_id` → `unidades.id`
- `series_recorrentes.tipo_consulta_id` → `tipos_consulta.id`
- `series_recorrentes.sala_id` → `salas.id` (ON DELETE SET NULL)
- `series_recorrentes.criado_por_id` → `usuarios.id`
- `consultas.serie_id` → `series_recorrentes.id` (ON DELETE SET NULL)
- Uma série gera N consultas; cada consulta pertence a no máximo uma série.
- Consultas avulsas (não recorrentes) têm `serie_id = NULL`.

## 10. Endpoints e contratos da API

Todos com prefixo `/api/recorrencia`, tag `recorrencia`.

### Criar série

`POST /api/recorrencia/series`
- Corpo: `paciente_id`, `profissional_id`, `unidade_id`, `tipo_consulta_id`, `sala_id` (opcional), `data_inicial`, `horario`, `duracao_min`, `periodicidade`, `dias_semana` (opcional), `quantidade_sessoes` (opcional), `data_final` (opcional), `observacao` (opcional)
- Resposta 201: série criada + lista de ocorrências criadas
- 409: conflitos listados (datas e motivos)
- 422: validação de negócio
- Permissão: `exige_perfil("admin", "recepcao", "profissional")`
- Audita `serie.criar`

### Listar séries

`GET /api/recorrencia/series`
- Query: `paciente_id`, `profissional_id`, `unidade_id`, `ativa`, `periodicidade`, `data_inicial_de`, `data_inicial_ate`, `pagina`, `por_pagina`
- Resposta paginada: `itens` (série resumida), `total`, `pagina`, `paginas`
- Permissão: autenticado (qualquer perfil, com isolamento por unidade)
- Sem auditoria (leitura de catálogo)

### Detalhe da série

`GET /api/recorrencia/series/{serie_id}`
- Resposta: série + todas as ocorrências (consultas com status)
- Permissão: autenticado, isolamento por unidade (403/404 se não autorizado)

### Editar configuração da série

`PATCH /api/recorrencia/series/{serie_id}`
- Corpo: campos opcionais de configuração (horario, duracao_min, observacao, tipo_consulta_id, sala_id)
- Aplica apenas a ocorrências futuras não realizadas
- Permissão: `exige_perfil("admin", "recepcao", "profissional")`
- Audita `serie.editar`

### Cancelar série

`POST /api/recorrencia/series/{serie_id}/cancelar`
- Cancela todas as ocorrências futuras ativas (`marcada`, `confirmada`)
- Permissão: `exige_perfil("admin", "recepcao", "profissional")`
- Audita `serie.cancelar`

### Encerrar série

`POST /api/recorrencia/series/{serie_id}/encerrar`
- Define `ativa = false`
- Permissão: `exige_perfil("admin", "recepcao", "profissional")`
- Audita `serie.encerrar`

### Editar ocorrência individual

`PATCH /api/recorrencia/ocorrencias/{consulta_id}`
- Corpo: campos editáveis (inicio, fim, status, observacao, etc.)
- Apenas aquela consulta; não afeta a série nem outras ocorrências
- Não permite alterar consulta realizada/atendimento finalizado
- Permissão: `exige_perfil("admin", "recepcao", "profissional")`
- Audita `ocorrencia.editar`

### Cancelar ocorrência

`POST /api/recorrencia/ocorrencias/{consulta_id}/cancelar`
- Cancela aquela consulta (regras de cancelamento existentes)
- Permissão: `exige_perfil("admin", "recepcao", "profissional")`
- Audita `ocorrencia.cancelar`

### Editar esta e próximas ocorrências

`PATCH /api/recorrencia/series/{serie_id}/proximas`
- Corpo: novas configurações (horario, duracao_min, tipo_consulta_id, etc.)
- Aplica a partir da ocorrência informada (por consulta_id ou data) até o fim da série
- Pula consultas realizadas
- Permissão: `exige_perfil("admin", "recepcao", "profissional")`
- Audita `serie.editar` (com detalhes de "proximas")

### Cancelar esta e próximas ocorrências

`POST /api/recorrencia/series/{serie_id}/proximas/cancelar`
- Cancela a ocorrência informada e todas as futuras ativas
- Permissão: `exige_perfil("admin", "recepcao", "profissional")`
- Audita `serie.cancelar`

## 11. Validação de disponibilidade e conflitos

Cada ocorrência candidata é validada contra:
- Grade horária do profissional para aquele dia da semana
- Bloqueios do profissional no intervalo
- Consultas ativas do profissional que se sobrepõem (`STATUS_ATIVOS`)
- Feriados da unidade na data da ocorrência
- Sala disponível (quando `sala_id` informado)
- Unidade funcionando naquele dia/horário

Conflitos são agregados e retornados em uma resposta 409 com:
- `ocorrencias_conflitantes`: lista de `{numero_sessao, data, horario, motivo}`
- `total_conflitos`, `total_ocorrencias`

## 12. Tratamento de feriados e indisponibilidades

- Feriados da unidade (tabela `feriados` existente) são tratados como conflito: a ocorrência cai em feriado → conflito com motivo "feriado".
- Bloqueios do profissional (tabela `bloqueios` existente) são tratados como conflito.
- Se a unidade não funciona naquele dia da semana (fora de `dias_funcionamento`) → conflito.

## 13. Alteração e cancelamento de séries

### Edição de série (configuração)

Altera campos da série (horário, duração, tipo de consulta, sala, observação). Aplica apenas a ocorrências futuras com status `marcada` ou `confirmada`. Consultas realizadas, em atendimento, canceladas ou falta não são alteradas. Se a nova configuração gerar conflito em alguma ocorrência futura, a edição é rejeitada integralmente (rollback).

### Edição de ocorrência individual

Modifica apenas a consulta informada. Não propaga para a série nem para outras ocorrências. Não permite alterar consulta com status `realizada`, `em_atendimento`, `cancelada_paciente`, `cancelada_clinica` ou `faltou`.

### Edição de desta e próximas

Aplica novas configurações a partir de uma ocorrência específica (inclusive) até o fim da série. Pula consultas realizadas. Se houver conflito em alguma ocorrência futura, rejeita integralmente.

### Cancelamento de ocorrência

Segue as regras existentes de cancelamento de consulta (`pode_cancelar` em `app/agendamento/service.py`). Paciente só pode cancelar com ≥ 24h de antecedência; clínica cancela a qualquer momento (antes de realizada).

### Cancelamento de série

Cancela todas as ocorrências futuras ativas (`marcada`, `confirmada`). Consultas já realizadas permanecem intocadas.

### Encerramento de série

Define `ativa = false`. Não altera consultas existentes. A série não aparece mais em listagens de séries ativas.

## 14. Integração com notificações e lembretes

- `notificar_consulta_marcada` é chamada para cada consulta criada na série (uma notificação por consulta).
- Lembretes automáticos (`lembretes_consulta`) são criados para cada consulta, seguindo o fluxo existente.
- `notificar_consulta_cancelada_clinica` é chamada quando a clínica cancela uma ocorrência ou série.
- `notificar_consulta_remarcada` quando uma ocorrência é remarcada.
- Edições em lote (esta e próximas, toda série) notificam apenas as ocorrências efetivamente alteradas, evitando duplicidade.

## 15. Integração com calendário e PEP

- Consultas de séries aparecem no calendário existente (agenda do profissional, fila da recepção) como consultas normais, com `serie_id` para identificação.
- O calendário frontend identifica visualmente consultas recorrentes (chip ou ícone discreto, compatível com temas claro/escuro).
- Consultas de séries aparecem no PEP do paciente como qualquer outra consulta.
- Exportação iCal inclui consultas de séries como eventos individuais.

## 16. Segurança, auditoria e isolamento por unidade

- Autenticação via JWT existente (`exige_perfil`, `usuario_atual`).
- Isolamento por unidade: admin = todas; recepção = vinculadas via `recepcao_unidade`; profissional = vinculadas via `profissional_unidade` (usando `Profissional.usuario_id = usuario.id`).
- `unidade_id` da série é definida pelo backend, nunca aceita do frontend para autorização.
- Paciente acessa apenas suas próprias séries.
- Eventos de auditoria: `serie.criar`, `serie.editar`, `serie.cancelar`, `serie.encerrar`, `ocorrencia.editar`, `ocorrencia.cancelar` — gravados na mesma transação, com `detalhes` objetivos.
- `usuario = None` (perfil `sistema`) para operações automáticas.

## 17. Experiência do usuário e responsividade

### Criação de série

Adicionada opção "Agendamento recorrente" ao fluxo de agendamento existente (recepção). O agendamento simples continua funcionando exatamente como antes.

Formulário com:
- Seleção de paciente (busca existente)
- Profissional e unidade
- Tipo de consulta
- Sala (quando a unidade tem salas)
- Data e horário inicial
- Duração (do tipo de consulta)
- Periodicidade (diária, semanal, quinzenal, mensal)
- Dias da semana (semanal/quinzenal)
- Condição de encerramento (quantidade de sessões ou data final)
- Observações
- Resumo visual das datas previstas (prévia)

Antes da confirmação, exibe prévia das ocorrências e alerta sobre conflitos.

### Gestão de séries

- Listagem com busca por paciente/profissional, filtros por status e período.
- Detalhe com todas as ocorrências.
- Ações: editar ocorrência, editar desta e próximas, cancelar ocorrência, cancelar série, encerrar série.
- Confirmações claras antes de operações em lote.

### Responsividade e acessibilidade

- Reutiliza componentes compartilhados (`EstadoVazio`, `Spinner`, `Modal`, `Paginacao`, `BotaoTema`).
- Tema claro e escuro.
- Responsividade (mobile-first).
- Navegação por teclado.
- Mensagens de sucesso e erro em português.
- Estados vazios e de carregamento.
- Não introduz novo design system.

## 18. Estratégia de testes

### Backend (pytest)

- Criação de séries (todas as periodicidades)
- Cálculo de ocorrências (semanal, quinzenal, mensal)
- Fim de mês e anos bissextos (dia 31 → último dia do mês)
- Conflitos de profissional, sala, feriado, bloqueio
- Criação integral e rollback (conflito → nenhuma consulta criada)
- Concorrência (duas criações simultâneas)
- Isolamento por unidade
- Autorização por perfil
- Edição de ocorrência individual
- Edição desta e próximas
- Cancelamento parcial e integral
- Proteção de consultas realizadas
- Integração com notificações
- Auditoria (eventos na mesma transação)
- Migração Alembic (upgrade + downgrade)

### Frontend (Vitest + Testing Library)

- Formulário de recorrência
- Prévia de ocorrências
- Tratamento de conflitos
- Criação de séries
- Listagem e filtros
- Visualização no calendário
- Edição individual e em lote
- Cancelamento
- Permissões
- Estados de erro e carregamento

## 19. Critérios de aceite

Cada critério vira pelo menos um teste.

**Backend:**
1. Cria série com periodicidade semanal (12 sessões) → 12 consultas criadas, cada uma com `serie_id`.
2. Cria série com periodicidade mensal iniciando em 31/01 → 28/02 (ou 29/02 em bissexto) como última ocorrência de fevereiro.
3. Conflito de profissional em qualquer ocorrência → 409, nenhuma consulta criada, rollback completo.
4. Conflito de sala → 409 com lista de conflitos.
5. Feriado na data de uma ocorrência → conflito reportado.
6. Série com apenas `quantidade_sessoes` → criado exatamente aquele número de ocorrências.
7. Série com apenas `data_final` → ocorrências até essa data.
8. Série com ambas → encerra na que ocorre primeiro.
9. Isolamento por unidade: recepção não vê séries de outras unidades.
10. Profissional não cria série em unidade não vinculada → 403.
11. Edição de ocorrência individual não afeta outras da série.
12. Edição de desta e próximas não altera consultas realizadas.
13. Cancelamento de série cancela apenas ocorrências futuras ativas.
14. Encerramento de série define `ativa = false`.
15. Auditoria registra `serie.criar`, `serie.editar`, `serie.cancelar`, `serie.encerrar`, `ocorrencia.editar`, `ocorrencia.cancelar`.
16. Migração Alembic cria `series_recorrentes` e `consultas.serie_id`; downgrade remove.
17. Suíte completa backend passa.
18. Build de produção frontend passa.

**Frontend:**
19. Formulário de recorrência exibe campos de periodicidade e encerramento.
20. Prévia de ocorrências é exibida antes da confirmação.
21. Conflitos são exibidos com datas e motivos.
22. Criação de série chama o endpoint correto.
23. Listagem de séries exibe séries com filtros.
24. Consultas recorrentes são identificadas no calendário.
25. Edição de ocorrência individual funciona.
26. Cancelamento de série funciona.
27. Estados de erro e carregamento são exibidos.

## 20. Riscos, limitações e decisões técnicas

- **Criação integral (tudo ou nada):** escolhida para evitar estado inconsistente. Uma série com um único conflito é rejeita por completo. O usuário recebe a lista de conflitos para ajustar e tentar novamente.
- **Mensal com dia inexistente:** usa-se o último dia do mês (ex.: 31/01 → 28/02). Documentado explicitamente.
- **Não há criação parcial:** conforme requisito "Não reservar parcialmente uma série sem informar claramente o resultado", a política é integral.
- **Cada consulta é independente:** uma consulta de série pode ser cancelada/remarcada individualmente sem afetar a série. A série é um grupo, não um bloqueio rígido.
- **Notificações por consulta:** cada ocorrência gera sua própria notificação `consulta_marcada`, consistente com consultas avulsas. Nenhuma notificação em massa para evitar duplicidade.
- **Sala alocada por consulta:** cada consulta da série passa pela alocação de sala existente (`salas.alocar`), respeitando o lock da unidade.
- **Não há alteração de spec histórica:** esta spec complementa as existentes; nenhuma spec antiga é modificada.

## 21. Melhorias para versões futuras

- Criação parcial de série (criar ocorrências válidas, reportar as conflitantes).
- Personalização de ocorrências individuais dentro da série (horários diferentes).
- Reagendamento automático de ocorrências em feriado.
- Sincronização com calendário externo.
- Lista de espera para ocorrências conflitantes.
- Relatório de ocupação por série.
- Regras de recorrência personalizada (ex.: todo dia 15, último sexta do mês).