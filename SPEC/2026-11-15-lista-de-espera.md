# Lista de Espera Inteligente (V1)

Data: 2026-11-15
Status: implementação em andamento (nenhum commit até revisão)
Base: análise técnica aprovada; decisões de negócio definidas abaixo.

## Contexto

Quando uma consulta futura é cancelada, a vaga volta ao público. A lista de espera permite
que o paciente se inscreva com critérios e receba uma **oportunidade** (convite) quando uma
vaga compatível for liberada. O paciente precisa **aceitar explicitamente**; nada é marcado
automaticamente.

## Decisões de negócio

- Especialidade obrigatória na inscrição; tipo, profissional, unidade e período opcionais.
- Máximo de 5 inscrições ativas por paciente.
- Prioridade: FIFO pela inscrição ativa mais antiga (desempate por id).
- Prazo padrão de aceite: 24h, limitado a `início da vaga − 2h`; prazo não futuro ⇒ não cria oferta.
- A vaga **não é reservada**: permanece pública; o aceite valida transacionalmente.
- Só um convite `pendente` por intervalo conflitante do mesmo profissional.
- Recepção não cancela inscrições nem aceita ofertas em nome do paciente na V1.
- Inscrições com data final ultrapassada são encerradas como `expirada` (reaper lazy).
- Seed não cria inscrições, ofertas nem notificações fictícias.

## Regras de negócio

### Inscrição (RN01–RN08)
- RN01. Especialidade obrigatória; tipo compatível com a especialidade quando informado.
- RN02. Profissional informado deve estar ativo, atender a especialidade e (se unidade informada) a unidade.
- RN03. Unidade informada deve estar ativa.
- RN04. `data_inicio <= data_fim`; janela e período (`manha` 6–12, `tarde` 12–18, `noite` 18–24) filtram o matching.
- RN05. Máximo de 5 inscrições ativas simultâneas por paciente.
- RN06. Inscrição duplicada (mesmos critérios completos, incluindo profissional) é recusada (aplicação + índice único parcial no banco).
- RN07. Só o paciente dono cancela a própria inscrição (`ativa → cancelada`); recepção só consulta na V1.
- RN08. `data_fim` no passado ⇒ inscrição `expirada` (reaper) e fora do matching.

### Oferta (RN09–RN20)
- RN09. Estados: `pendente`, `aceita`, `recusada`, `expirada`, `indisponivel` (todos os finais são terminais).
- RN10. Oferta guarda snapshot da vaga (profissional, unidade, tipo, início, fim) + `expira_em`, `respondida_em`, `consulta_criada_id`.
- RN11. FIFO: inscrição ativa compatível mais antiga; uma oferta por paciente por vaga (a inscrição mais antiga do paciente).
- RN12. Não oferecer vaga passada ou com antecedência < 2h; `expira_em = min(agora + 24h, início − 2h)`.
- RN13. Um paciente não recebe duas ofertas para a mesma vaga (`UNIQUE (inscricao_id, consulta_origem_id)`).
- RN14. Só um `pendente` por intervalo conflitante do mesmo profissional (locks com ordem fixa + verificação transacional + índice único parcial em `(profissional_id, inicio)`).
- RN15. Agendamento público invalida (`indisponivel`) ofertas pendentes sobrepostas, na mesma transação; o aceite exclui a própria oferta da invalidação.
- RN16. Aceite: lock do profissional → lock da oferta → pendente? → não expirou? → inscrição ativa? → horário livre? → revalidações do agendamento → cria consulta reusando `_criar` → oferta `aceita` + `consulta_criada_id` → notifica `consulta_marcada` → um commit.
- RN17. Vaga ocupada por terceiro: oferta `indisponivel` persistida e resposta 409 controlada.
- RN18. Recusa: `recusada` + `respondida_em` + avanço ao próximo candidato (se a vaga continuar livre), tudo transacional.
- RN19. Expiração lazy (sem threads/processos): reaper idempotente disparado ao listar ofertas, antes de aceitar/recusar, ao liberar vagas e no painel da recepção; usa lock do profissional + reconsulta com dupla checagem.
- RN20. Notificação `oportunidade_vaga` (uma por oferta, `oferta_id` na notificação) informa profissional, unidade, data/hora e prazo, e deixa claro que o horário não fica reservado.

## Banco de dados

Tabelas novas (migration `a9c8b7d6e5f4`, down_revision `f1e2d3c4b5a6`):

- `inscricoes_espera`: paciente (FK CASCADE), especialidade, tipo (nulo), profissional (nulo), unidade (nulo), `data_inicio`, `data_fim`, `periodo` (nulo), `status`, `criado_em`.
  - CHECKs: status, periodo, datas.
  - Índice único parcial `uq_inscricoes_ativas` (COALESCE nos FKs nulos) WHERE `status='ativa'`.
  - Índices: paciente; (status, data_fim); (especialidade, status).
- `ofertas_vaga`: inscrição (FK CASCADE), consulta origem, consulta criada (nula), profissional, unidade, tipo, `inicio`, `fim`, `status`, `expira_em`, `respondida_em`, `criado_em`.
  - CHECKs: status, `inicio < fim`.
  - UNIQUE `(inscricao_id, consulta_origem_id)`.
  - Índice único parcial `(profissional_id, inicio)` WHERE `status='pendente'`.
  - Índices: (status, expira_em); consulta_origem; profissional; inscrição.
- `notificacoes`: coluna `oferta_id` (FK SET NULL) + CHECK de tipo ampliado com `oportunidade_vaga` (tipos antigos preservados).

Limitação documentada do downgrade: falha (de forma transacional, sem estado parcial) se existirem notificações `oportunidade_vaga`; remover essas linhas antes do downgrade.

## Endpoints

Paciente (perfil `paciente`):
- `POST /api/espera/inscricoes` (201) · `GET /api/espera/inscricoes` · `POST /api/espera/inscricoes/{id}/cancelar` (204)
- `GET /api/espera/ofertas` (paginação; pendentes primeiro; dispara reaper)
- `POST /api/espera/ofertas/{id}/aceitar` (201, ConsultaOut) · `POST /api/espera/ofertas/{id}/recusar` (204)
- `GET /api/espera/opcoes` (especialidades com tipos + unidades ativas, para o formulário)

Recepção/admin (perfil `recepcao`, `admin`):
- `GET /api/espera/unidades/{unidade_id}/inscricoes` — filtros: status, especialidade, profissional, intervalo de datas; paginação.
- `GET /api/espera/unidades/{unidade_id}/ofertas` — idem; dispara reaper.
- Recepção restrita às unidades vinculadas (`_validar_acesso_unidade`); admin, todas.

## Frontend

- `features/espera/`: `tipos.ts`, `InscricaoForm.tsx`, `MinhasInscricoes.tsx`, `Oportunidades.tsx`, `PainelEspera.tsx`.
- Rotas: `/espera/inscricoes`, `/espera/ofertas` (paciente); `/recepcao/espera` (recepção/admin).
- Menus: paciente "Lista de espera" e "Minhas oportunidades"; recepção/admin "Lista de espera".
- Notificação `oportunidade_vaga` navega para `/espera/ofertas?oferta={id}` com destaque.
- Oportunidades: contagem regressiva visual (a validade final é sempre do backend); aceitar/recusar; confirmação com link para Minhas consultas; estados expirada/indisponível claros.
- Painel: abas Inscrições/Ofertas com contagens, filtros e paginação.

## Critérios de aceitação

Os 27 testes de backend e os 14 cenários de frontend listados na spec de implementação;
suítes completas (backend e frontend) e build devem passar.

## Correções da auditoria técnica (2026-11-17)

Auditoria da V1 apontou dois problemas médios; esta seção os corrige e prevalece sobre o
texto anterior no que conflitar.

### M1 — Ordem única de locks (deadlock entre cancelar e remarcar)

Ordem global de locks: **linha da consulta → linha do profissional → linhas de oferta**.

- `cancelar()` e `remarcar()` bloqueiam primeiro a consulta com
  `SELECT ... FOR UPDATE OF consultas` (padrão `obter_para_transicao` do atendimento,
  com `populate_existing` para reler o estado atual após o lock) e só depois o
  profissional; o flush do UPDATE da consulta acontece antes do lock do profissional.
- O perdedor de uma corrida relê o estado novo sob o lock e recebe conflito controlado
  (422), nunca `DeadlockDetected`/HTTP 500.
- Nenhum caminho bloqueia profissional antes de consulta; a criação de ofertas continua
  sob o lock do profissional (reaper, aceite, recusa e `liberar_vaga`).

### M2 — Ofertas vencidas fora do lote do reaper e IntegrityError

- Antes de criar oferta para um intervalo (`liberar_vaga` e avanço do reaper/recusa),
  ofertas pendentes **vencidas** que conflitem com o intervalo são expiradas de forma
  direcionada, sob o lock do profissional — sem depender do lote de 50 do reaper.
- A criação de oferta roda em **savepoint**: violações esperadas de unicidade
  (`uq_ofertas_pendentes_inicio`, `uq_ofertas_inscricao_vaga`) não derrubam a transação
  do cancelamento/remarcação, não criam duplicata e não geram notificação duplicada.
- `_commit` identifica a constraint violada: só o conflito esperado de agendamento
  (`uq_consultas_profissional_inicio_ativa`) vira 409; demais erros de integridade
  propagam (não são mascarados).

Critérios de aceitação adicionais: testes de concorrência A–E desta correção, em
PostgreSQL real (mesma infraestrutura do conftest), com suítes completas verdes.

## Fora do escopo (V1)

- Reserva/bloqueio público da vaga durante o convite.
- Cancelamento de inscrição pela recepção; aceite em nome do paciente.
- Endpoint público/não autenticado de reaper; notificações externas (e-mail/SMS/WhatsApp).
- Dados fictícios de lista de espera no seed.
