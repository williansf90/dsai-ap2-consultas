# Avaliações e Reputação dos Profissionais (V1)

Data: 2026-11-15
Status: implementação em andamento (nenhum commit até revisão)

## Contexto

O MarcaConsulta já possui agendamento, notificações internas, check-in, fila da recepção e
atendimento médico. Esta parte adiciona **avaliação da consulta pelo paciente** e
**reputação pública do profissional**, integrada à arquitetura existente, preservando tudo
que já funciona.

Os campos `nota_media` e `total_avaliacoes` já existem nos schemas públicos
(`app/busca/schemas.py`), mas hoje são apenas defaults (`null` / `0`). Nesta parte eles
passam a ser produzidos por agregação real das avaliações.

## Regras de negócio

### Avaliação pelo paciente

- RN01. Somente o paciente proprietário da consulta pode avaliar.
- RN02. Somente consultas com status `realizada` podem receber avaliação. Consultas
  `marcada`, `confirmada`, `em_atendimento`, `cancelada_*` e `faltou` não podem.
- RN03. Cada consulta tem no máximo uma avaliação (regra de aplicação + unicidade no banco).
- RN04. A nota é obrigatória, inteira, de 1 a 5 estrelas.
- RN05. O comentário é opcional, com limite de 1.000 caracteres.
- RN06. O paciente não pode avaliar consultas de outros pacientes.
- RN07. Profissionais, recepcionistas e administradores não podem registrar avaliações.
- RN08. Tentativa duplicada retorna 409, sem erro interno inesperado.
- RN09. V1 não permite excluir ou alterar uma avaliação após o envio.

### Nota média do profissional

- RN10. A média é calculada sobre as avaliações válidas recebidas.
- RN11. A média é arredondada para uma casa decimal.
- RN12. A quantidade total de avaliações é exibida junto à média.
- RN13. Sem avaliações: `nota_media = null` e `total_avaliacoes = 0`.
- RN14. Não usar notas fictícias nem valores padrão artificiais.

### Privacidade

- RN15. Nunca expor publicamente nome, e-mail, telefone ou outros dados pessoais do paciente.
- RN16. Comentários públicos aparecem associados apenas à identificação genérica
  "Paciente verificado".
- RN17. Um paciente não consegue consultar informações privadas de outros pacientes.

## Banco de dados

- Nova tabela `avaliacoes` (não existe hoje):
  - `id` (PK)
  - `consulta_id` (FK `consultas.id`, ondelete CASCADE, **UNIQUE** — uma avaliação por consulta no banco)
  - `nota` (inteiro, CHECK 1..5)
  - `comentario` (texto opcional, CHECK ≤ 1.000 caracteres)
  - `criado_em` (timestamptz, default now)
- Paciente e profissional são derivados da consulta (sem duplicar dados).
- Migration Alembic nova (head atual: `d4a8c1e6b3f2`); não modificar migrations antigas
  nem resetar banco.
- A mesma migration altera o CHECK `ck_notificacoes_tipo` para incluir
  `consulta_realizada`.

## Backend / API

- `POST /api/consultas/{consulta_id}/avaliacao` (paciente dono) — corpo
  `{ nota: 1..5, comentario?: ≤1000 }`; 201 com a avaliação; 404 consulta alheia/inexistente;
  422 status não elegível; 409 duplicada.
- `GET /api/consultas/{consulta_id}/avaliacao` (paciente dono) — a própria avaliação; 404 se não houver.
- `GET /api/publico/profissionais/{profissional_id}/avaliacoes` — avaliações públicas
  paginadas (nota, comentário, data, autor sempre "Paciente verificado"); lista vazia quando não há.
- `GET /api/avaliacoes/minhas` (profissional autenticado) — média, total e lista paginada
  das próprias avaliações; 404 se o usuário não tem cadastro de profissional; restrito ao próprio.
- `GET /api/publico/profissionais/{profissional_id}` — passa a retornar `nota_media` e
  `total_avaliacoes` reais, sem quebrar o contrato atual.
- A listagem `GET /api/publico/profissionais` (busca) também passa a preencher `nota_media`
  com dados reais, sem N+1.
- `GET /api/consultas/minhas` — cada consulta ganha o campo `avaliada: boolean`.
- Notificação interna `consulta_realizada` criada ao finalizar o atendimento
  (`em_atendimento → realizada`), direcionando para a consulta correspondente.

## Frontend

### Paciente (Minhas Consultas)

- Botão "Avaliar atendimento" somente em consultas `realizada` ainda não avaliadas.
- Formulário com cinco estrelas selecionáveis, nota obrigatória.
- Comentário opcional com contador e limite de 1.000 caracteres.
- Confirmação após envio; após avaliar, a consulta aparece como avaliada.
- Sem envios repetidos pela interface.

### Profissional (Minhas Avaliações)

- Nova rota `/profissional/avaliacoes` (perfil profissional) com nota média, total e lista
  das avaliações recebidas (estrelas, comentário, data).
- Sem dados pessoais do paciente.

### Perfil público

- Nota média em destaque com estrelas e quantidade de avaliações.
- Lista paginada de comentários públicos.
- Sem avaliações: "Este profissional ainda não possui avaliações." (sem estrelas artificiais).

### Notificações

- Ao clicar em uma notificação de consulta, direcionar para a consulta correspondente em
  Minhas Consultas (`/minhas-consultas?consulta=<id>`).

## Critérios de aceitação (cada um vira pelo menos um teste)

Backend: (1) paciente avalia consulta realizada; (2) não avalia consulta de outro;
(3) não avalia `marcada`; (4) não avalia cancelada; (5) não avalia `faltou`; (6) não
duplica avaliação; (7) nota < 1 rejeitada; (8) nota > 5 rejeitada; (9) comentário > 1.000
rejeitado; (10) comentário vazio permitido; (11) média correta; (12) total correto;
(13) perfil sem avaliações → `null`/0; (14) público não revela dados pessoais;
(15) profissional só consulta as próprias avaliações.

Frontend: botão só nas elegíveis; ausência nas não concluídas; formulário de estrelas;
validação do comentário; envio e confirmação; ocultação após avaliação; exibição de média
e quantidade; estado sem avaliações.

## Fora do escopo

- Excluir ou alterar avaliações após o envio (V2).
- Notificações externas (e-mail, SMS, WhatsApp).
- Notas fictícias ou dados simulados de reputação no seed.
- Avaliação de consulta sem atendimento concluído.
