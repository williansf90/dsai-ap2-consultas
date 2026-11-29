# Gestão de Termos de Consentimento e Aceite Eletrônico — MVP (2026-11-29)

Modelos de termos de consentimento, versões imutáveis, disponibilização segura a pacientes,
aceite ou recusa eletrônica e integração com o Prontuário Eletrônico do Paciente (PEP).
Complementa `SPEC/2026-11-29-prontuario-eletronico.md` (política de visibilidade e PEP
reutilizados), `SPEC/2026-11-29-documentos-exames-prontuario.md` (padrão de metadados e
armazenamento) e `SPEC/2026-11-28-trilha-de-auditoria.md` (novos eventos auditados).

## 1. Contexto e justificativa

Clínicas precisam formalizar consentimentos de pacientes (ex.: uso de imagem, compartilhamento
de dados, procedimentos, telemedicina) com evidência de que o paciente leu e concordou.
Hoje não há módulo para cadastrar modelos de termos, preservar versões imutáveis,
disponibilizá-los ao paciente nem registrar o aceite com evidências vinculadas ao prontuário.
A funcionalidade preenche essa lacuna, integrada ao PEP existente e auditada na trilha atual.

## 2. Objetivo e resultados esperados

Permitir que clínicas cadastrem modelos de termos de consentimento, preservem versões
imutáveis a cada edição, disponibilizem esses documentos a pacientes específicos por meio de
link individual e seguro, registrem o aceite ou recusa eletrônica com evidências (data/hora,
versão exata do termo, nome declarado pelo paciente) e exponham a situação no prontuário
eletrônico do paciente. O paciente não precisa acessar o painel administrativo da clínica para
realizar o aceite.

## 3. Escopo funcional do MVP

### Incluído

- Cadastro de modelos de termos de consentimento por usuários autorizados (categoria, unidade,
  versão inicial e conteúdo; situação ativa/inativa).
- Edição de modelo: cria uma nova versão imutável em `versoes_termos_consentimento`; o
  conteúdo da versão anterior permanece preservado para termos já aceitos.
- Ativação e desativação de modelos.
- Consulta de modelos por usuários autenticados, respeitando isolamento por unidade;
  modelos inativos visíveis apenas a admin e recepção.
- Disponibilização de um termo a um paciente específico, gerando token individual e seguro
  com prazo de expiração.
- Fluxo do paciente: acessar o conteúdo da versão preservada via link seguro, aceitar ou recusar,
  informando nome completo como identificação declarada.
- Registro de evidências do aceite/recusa: data/hora (UTC no banco, exibida no fuso local
  configurado via `APP_TIMEZONE` / `FUSO_LOCAL`), versão exata do termo, IP e user-agent,
  nome declarado.
- Impedimento de alteração retroativa de termo já aceito (a versão aceita fica preservada).
- Situação de cada termo no prontuário do paciente: pendente, aceito, recusado ou expirado.
- Consulta do histórico de solicitações de aceite do paciente (prontuário), com filtro por
  `status`.
- Geração de PDF do termo aceito a partir da versão preservada, com dados de evidência
  (biblioteca reportlab já presente).
- Eventos de auditoria para cadastro, edição, ativação/desativação, disponibilização,
  aceite, recusa e expiração.

### Fora do escopo (ficam para versões futuras)

- Assinatura eletrônica qualificada com certificado digital. O aceite do MVP é eletrônico
  simples: não há promessa de validade jurídica absoluta nem equivalência a assinatura
  qualificada.
- Envio automático por e-mail do link de aceite (o link é gerado; o envio fora do escopo).
- OCR, indexação ou análise do conteúdo dos termos.
- Revogação individual de aceite já registrado (o aceite é imutável; a recusa ou novo termo
  ficam para evolução).
- Armazenamento em object storage (S3-compatível); PDF gerado sob demanda e não armazenado.
- Fluxo de reaceite automático quando o termo é atualizado (fica para evolução).
- Assinatura por representante legal ou responsável.

## 4. Fluxos de utilização

### Fluxo da clínica (admin/recepção/profissional autorizado)

1. O usuário autorizado cadastra um modelo de termo (categoria, unidade, versão inicial e
   conteúdo). A versão é gravada como imutável em `versoes_termos_consentimento`.
2. O modelo fica ativo e disponível para disponibilização na sua unidade.
3. O usuário disponibiliza o termo para um paciente específico: o sistema gera um token
   seguro, armazena seu hash, define um prazo de expiração e cria uma solicitação com status
   `pendente`.
4. O link é entregue ao paciente por meios externos ao sistema (ex.: impresso, WhatsApp,
   e-mail externo) — a entrega não é função deste módulo.
5. O usuário consulta o status dos termos disponibilizados (pendente, aceito, recusado,
   expirado) no prontuário do paciente, com filtro por `status`.

### Fluxo do paciente

1. O paciente recebe o link individual e seguro do termo (por meio externo ao sistema).
2. O paciente acessa o link e visualiza o conteúdo integral da versão preservada do termo
   (sem necessidade de entrar no painel administrativo da clínica; a leitura é pública
   mediante o token).
3. Para aceitar ou recusar, o paciente se identifica pelo nome completo e confirma a leitura.
4. O sistema registra o aceite/recusa com evidências e exibe confirmação.
5. O paciente pode consultar o histórico de seus termos no prontuário eletrônico.

## 5. Regras de negócio

- **RN1 — Identificação pela sessão.** Usuários da clínica são identificados exclusivamente
  pela sessão autenticada; nenhum identificador vindo do cliente altera a autorização.
- **RN2 — Modelo ativo para disponibilização.** Somente termos ativos podem ser
  disponibilizados a pacientes.
- **RN3 — Versão imutável.** Ao editar um termo, uma nova versão é criada em
  `versoes_termos_consentimento`; a versão anterior permanece imutável e continua vinculada
  aos aceites já registrados. O PDF é sempre gerado a partir da versão preservada.
- **RN4 — Token seguro.** O token de disponibilização é gerado com `secrets.token_urlsafe()`
  (mesmo padrão de `tokens_renovacao`), é de uso único para aceite/recusa e expira na data
  definida. O hash (`hashlib.sha256`) é armazenado no banco; o token em texto claro nunca é
  persistido.
- **RN5 — Link de uso único para ação.** Após aceite ou recusa, o token não pode ser usado
  novamente para alterar a decisão. A leitura do conteúdo permanece acessível pelo token
  até a expiração.
- **RN6 — Identificação do paciente.** O aceite ou recusa exige o nome completo declarado
  pelo paciente, armazenado como identificação declarada (não é validação contra documento
  oficial).
- **RN7 — Expiração como estado final.** `expirado` é estado final. Um link expirado não
  pode ser reativado; se necessário, cria-se uma nova solicitação (novo token) para o mesmo
  paciente e versão. A expiração é processada de forma preguiçosa (on-demand) durante as
  operações de leitura e ação sobre o token; o evento `termo.expirar` é registrado uma
  única vez por solicitação, somente quando a transição `pendente → expirado` efetivamente
  ocorre.
- **RN8 — Isolamento de paciente.** Um paciente só pode aceitar/recusar termos
  disponibilizados a ele mesmo; tentativa de uso de token de outro paciente é tratada como
  inexistente (404). Quando há paciente autenticado, valida-se que ele é o proprietário da
  solicitação.
- **RN9 — Somente leitura para modelos antigos.** Termos com versões já aceitas não podem
  ter o conteúdo da versão aceita alterado; edição cria nova versão.
- **RN10 — Auditoria sem dados sensíveis.** Eventos registrados na trilha existente, na
  mesma transação, com detalhes objetivos (ids, categoria, versão, status). Nunca o
  conteúdo completo do termo nem IP/user-agent (esses ficam apenas na solicitação).
- **RN11 — Integridade transacional.** Operações que gravam modelo, versão, solicitação ou
  aceite registram a auditoria na mesma transação; falha → rollback completo.
- **RN12 — Atualização atômica.** A transição `pendente → expirado` e a decisão de
  aceite/recusa usam `UPDATE` condicional ao status atual, impedindo decisões concorrentes.
- **RN13 — Isolamento por unidade.** Modelos de termos pertencem a uma unidade
  (`unidade_id`). Listagem, consulta, edição e disponibilização respeitam o escopo de
  unidades autorizadas do usuário logado (admin: todas; recepção: vinculadas;
  profissional: vinculadas). `unidade_id` vindo do cliente nunca autoriza acesso.
  O campo `solicitacoes_aceite.unidade_id` é preenchido exclusivamente pelo backend,
  herdando `termos_consentimento.unidade_id` durante a disponibilização; o frontend
  não pode determinar esse valor.
- **RN14 — Vínculo paciente↔unidade para disponibilização.** O paciente deve possuir
  pelo menos uma consulta na unidade do termo (vínculo via `Consulta.paciente_id` e
  `Consulta.unidade_id`, mesma relação utilizada pelo PEP), garantindo que o paciente
  pode receber termos naquela unidade.

## 6. Estados e transições dos termos (solicitação de aceite)

| Estado | Significado | Transições permitidas |
|--------|-------------|----------------------|
| `pendente` | Link enviado, paciente ainda não decidiu | → `aceito`, → `recusado`, → `expirado` |
| `aceito` | Paciente aceitou o termo | final (não muda) |
| `recusado` | Paciente recusou o termo | final (não muda) |
| `expirado` | Link expirou sem decisão | final (não muda) |

Uma nova solicitação (novo token) deve ser criada para o mesmo paciente e versão quando
for necessário reenviar o link; o histórico da solicitação anterior permanece inalterado.

## 7. Requisitos de segurança e privacidade

- **Token como credencial de posse.** O link individual funciona como uma credencial de
  posse: quem detém o token pode ler o conteúdo do termo e realizar o aceite/recusa.
- **Validação de propriedade.** Quando há paciente autenticado, o sistema valida que ele é
  o proprietário da solicitação vinculada ao token. Quando não há autenticação, o token por
  si autoriza a ação.
- **Nome declarado ≠ identidade civil.** O nome declarado pelo paciente no aceite/recusa não
  representa validação de identidade civil; é apenas a identificação declarada como
  evidência do aceite.
- **Não se afirma identificação de paciente diferente via token público.** O sistema não
  consegue identificar um paciente diferente utilizando apenas um token público; o token
  identifica a solicitação, não a pessoa.
- **Proteção contra exposição do token.** O token nunca é gravado em logs, cabeçalhos
  `Referer`, cache nem enviado a recursos externos da página pública. A página de leitura via
  token não deve incluir scripts de terceiros que possam vazá-lo via `Referer`.
- **Token de alta entropia.** Gerado com `secrets.token_urlsafe()`, armazenado como hash
  SHA-256 no banco, nunca em texto claro.
- **Expiração de links.** Após a data definida, o token é inválido para ações de
  aceite/recusa. A leitura permanece acessível até a expiração.
- **Uso único para ação.** Após aceite/recusa, o token não altera mais a decisão.
- **Nenhum dado clínico nos logs de auditoria (RN10).**
- **LGPD.** Nome declarado, IP e user-agent são dados pessoais; armazenados apenas como
  evidência do aceite, com propósito limitado e transparente. IP e user-agent são mantidos
  pelo período de retenção da trilha de auditoria existente (não há expurgo automático neste
  MVP); não são duplicados nos `detalhes` de auditoria.
- **Não há criação de mecanismos paralelos de autenticação; reutiliza JWT e `exige_perfil()`.**

## 8. Regras de autorização por perfil

| Perfil | Cadastro/edição de modelo | Ativar/desativar | Disponibilizar a paciente | Aceitar/recusar (link) | Consultar histórico (PEP) | Auditoria |
|--------|---------------------------|------------------|-------------------------|------------------------|---------------------------|-----------|
| `admin` | sim (todas unidades) | sim (todas) | sim (todas) | não | sim (prontuário) | sim (todas unidades) |
| `recepcao` | sim (unidades vinculadas) | sim (vinculadas) | sim (vinculadas) | não | não | sim (unidades vinculadas) |
| `profissional` | sim (unidades vinculadas) | sim (vinculadas) | sim (vinculadas) | não | sim (prontuário) | não |
| `paciente` | não | não | não | sim (próprio token) | sim (próprio prontuário) | não |
| sem autenticação | 401 | 401 | 401 | leitura pública via token; ação exige identificação | 401 | 401 |

- **Unidades autorizadas do usuário:** o backend determina as unidades a partir das relações
  reais do banco: admin → todas as unidades ativas; recepção → unidades vinculadas via
  `recepcao_unidade (usuario_id ↔ unidade_id)`; profissional → unidades vinculadas via
  `profissional_unidade (profissional_id ↔ unidade_id)`, onde `profissional_id` é obtido a
  partir de `Profissional.usuario_id = usuario.id`. Paciente não gerencia termos.
- **Pertencimento do modelo:** `termos_consentimento.unidade_id` (FK `unidades.id`) define a
  unidade proprietária do modelo. `unidade_id` vindo do cliente nunca é usado como
  autorização.
- **Unidade da solicitação:** `solicitacoes_aceite.unidade_id` é preenchida
  exclusivamente pelo backend, herdando `termos_consentimento.unidade_id` durante a
  disponibilização. O frontend não envia nem pode determinar esse valor.
- **Validação da disponibilização:** o usuário deve ter acesso à unidade do termo; o
  paciente deve existir e ter `perfil = 'paciente'`; não deve existir solicitação
  `pendente` para o mesmo paciente e versão (senão → 409); o paciente deve possuir
  pelo menos uma consulta na unidade do termo (vínculo paciente↔unidade via
  `Consulta.paciente_id` e `Consulta.unidade_id`, mesma relação utilizada pelo PEP).
- **Isolamento nas operações:** listagem filtra por `unidade_id IN (unidades_autorizadas)`;
  consulta/detalhe/edição/ativação/desativação verificam que a unidade do termo está entre as
  autorizadas (senão → 403/404); PDF e histórico seguem a política de visibilidade do PEP.

## 9. Integração com PEP e trilha de auditoria

### Integração com PEP

No prontuário do paciente (`/prontuario/pacientes/:pacienteId`), uma seção "Termos de
consentimento" exibe a lista de solicitações com situação (`pendente`, `aceito`,
`recusado`, `expirado`), categoria, título, versão e data. Para termos aceitos, há
opção de baixar o PDF do termo aceito com os dados de evidência. Acesso segue as
permissões existentes do PEP (apenas perfil `profissional` e o próprio paciente). O
endpoint do PEP inclui filtro por `status`.

### Trilha de auditoria

Novos eventos na trilha existente (sem alterar a spec de auditoria):

| Operação | Ação registrada | Entidade | Unidade relacionada | Responsável |
|----------|-----------------|----------|---------------------|-------------|
| Cadastro de modelo de termo | `termo.criar` | `termo_consentimento` | unidade do modelo | admin/recepcao/profissional |
| Edição de modelo (nova versão) | `termo.editar` | `termo_consentimento` | unidade do modelo | admin/recepcao/profissional |
| Ativação de modelo | `termo.ativar` | `termo_consentimento` | unidade do modelo | admin/recepcao/profissional |
| Desativação de modelo | `termo.desativar` | `termo_consentimento` | unidade do modelo | admin/recepcao/profissional |
| Disponibilização a paciente | `termo.disponibilizar` | `solicitacao_aceite` | unidade do paciente | admin/recepcao/profissional |
| Aceite de termo | `termo.aceitar` | `solicitacao_aceite` | unidade do paciente | paciente |
| Recusa de termo | `termo.recusar` | `solicitacao_aceite` | unidade do paciente | paciente |
| Expiração de link | `termo.expirar` | `solicitacao_aceite` | unidade do paciente | sistema |

`detalhes` (objetivos, sem conteúdo do termo, sem IP nem user-agent):
`{ paciente_id, termo_id, versao_termo_id, solicitacao_id, status, categoria }`.
Expiração registra `usuario_id = NULL` e `perfil = 'sistema'`. O evento `termo.expirar` é
registrado uma única vez por solicitação, somente quando a transição `pendente → expirado`
efetivamente ocorre.

## 10. Proposta de arquitetura

### Backend — módulo `termos_consentimento`

Estrutura padrão: `app/termos_consentimento/{models,schemas,service,router}.py`.

- **`models.py`**: modelos SQLAlchemy (ver seção 11).
- **`schemas.py`**: schemas Pydantic para entrada/saída.
- **`service.py`**: regras de negócio, geração de hash de token, validações, auditoria,
  expiração preguiçosa, geração de PDF (reportlab).
- **`router.py`**: endpoints (ver seção 12).

### Frontend

Estrutura: `src/frontend/src/features/termos_consentimento/`.

- **Clínica**: lista de modelos, formulário de cadastro/edição, ativação/desativação,
  disponibilização a paciente.
- **Paciente**: página de leitura e aceite via link seguro (acessível sem painel admin),
  histórico de termos no prontuário.
- Reutiliza `EstadoVazio`, `Spinner`, `Modal`, `Paginacao`, `BotaoTema` e design system
  atual.

## 11. Proposta de entidades e alterações no banco de dados

Três novas tabelas (migração Alembic com downgrade):

### Tabela `termos_consentimento` (cabeçalho do modelo)

| Coluna | Tipo | Observações |
|--------|------|-------------|
| `id` | integer PK | identificador do modelo |
| `versao_atual_id` | FK `versoes_termos_consentimento.id`, nullable | versão atualmente vigente |
| `ativo` | boolean | se o modelo pode ser disponibilizado |
| `unidade_id` | FK `unidades.id`, indexada | unidade proprietária do modelo |
| `criado_por_id` | FK `usuarios.id` | usuário que cadastrou |
| `criado_em` | timestamp com fuso | `now()` do banco |
| `atualizado_em` | timestamp com fuso | `now()` do banco |

### Tabela `versoes_termos_consentimento` (versões imutáveis — preservação integral)

| Coluna | Tipo | Observações |
|--------|------|-------------|
| `id` | integer PK | identificador da versão |
| `termo_id` | FK `termos_consentimento.id`, indexada | modelo ao qual pertence |
| `numero_versao` | string(20) | número da versão (ex.: `1.0`, `1.1`) |
| `titulo` | string(200) | título da versão (preservado imutavelmente) |
| `categoria` | string(50) | categoria da versão (preservado imutavelmente) |
| `conteudo` | text | conteúdo imutável da versão (markdown ou texto plano) |
| `criado_por_id` | FK `usuarios.id` | usuário que criou a versão |
| `criado_em` | timestamp com fuso | `now()` do banco |

Uma única versão por linha; nenhuma coluna é atualizada após a criação (imutável). Todos os
dados necessários para reconstruir o documento aceito (`titulo`, `categoria`, `conteudo`,
`numero_versao`) estão nesta tabela. O PDF utiliza exclusivamente os dados da versão
referenciada por `solicitacoes_aceite.versao_termo_id`, sem buscar título, categoria ou
conteúdo mutável do modelo atual.

### Tabela `solicitacoes_aceite` (aceite/recusa do paciente)

| Coluna | Tipo | Observações |
|--------|------|-------------|
| `id` | integer PK | identificador da solicitação |
| `paciente_id` | FK `usuarios.id`, indexada | proprietário da solicitação |
| `versao_termo_id` | FK `versoes_termos_consentimento.id` | versão exata apresentada ao paciente |
| `status` | string(20) | CHECK `IN ('pendente','aceito','recusado','expirado')` |
| `token_hash` | string(64), unique, indexada | hash SHA-256 do token de acesso |
| `data_expiracao` | timestamp com fuso | prazo de validade do link |
| `data_resposta` | timestamp com fuso, nullable | quando o paciente aceitou ou recusou |
| `ip` | string(45), nullable | IP do cliente no momento da ação (evidência) |
| `user_agent` | string(255), nullable | user-agent do cliente (evidência) |
| `nome_declarado` | string(120), nullable | nome completo declarado pelo paciente |
| `unidade_id` | FK `unidades.id`, indexada | unidade herdada do modelo; preenchida exclusivamente pelo backend |
| `criado_em` | timestamp com fuso | `now()` do banco, indexado |

Índices: `paciente_id`, `versao_termo_id`, `token_hash`, `data_expiracao`, `criado_em` (desc),
`unidade_id`. Índice único parcial `uq_solicitacao_pendente_por_paciente_versao`
sobre `(paciente_id, versao_termo_id) WHERE status = 'pendente'`, impedindo duplicidade
de solicitações pendentes no nível do banco de dados.

### Validações e limites

- `data_expiracao`: deve ser futura no momento da criação; limite máximo configurável
  (ex.: 30 dias); não pode ser alterada após a criação.
- `numero_versao`: não vazio após `strip`, máx. 20.
- `titulo`: não vazio após `strip`, máx. 200.
- `categoria`: não vazio após `strip`, máx. 50.
- `conteudo`: não vazio após `strip`.
- `nome_declarado`: não vazio após `strip`, máx. 120.
- `ip`: máx. 45 (IPv4 ou IPv6).
- `user_agent`: máx. 255.

### Alterações no banco

- Nova migração Alembic criando as três tabelas, com downgrade que as remove.
- Nenhuma tabela existente é alterada.
- `solicitacoes_aceite.unidade_id` é preenchida exclusivamente pelo backend, herdando
  `termos_consentimento.unidade_id` durante a disponibilização; o frontend não envia
  esse campo.

## 12. Endpoints e contratos de API propostos

### Gestão de modelos (clínica)

#### `POST /api/termos-consentimento`

Cria um modelo de termo e sua primeira versão. Corpo: `categoria`, `unidade_id`,
`numero_versao`, `titulo`, `conteudo`, `ativo`. Resposta 201: o modelo criado. 400/422 nas
validações. Permissão: `exige_perfil("admin", "recepcion", "profissional")` com isolamento
por unidade. Audita `termo.criar`.

> **A confirmação do identificador real do perfil (`recepcao` vs `recepcion`) deve ser feita
> durante a implementação, consultando `app/auth/models.py` (`PERFIS`).**

#### `GET /api/termos-consentimento`

Lista modelos. Query: `categoria` (opcional), `ativo` (opcional), `unidade_id` (opcional,
filtrado pela autorização do usuário), `pagina`, `por_pagina`. Resposta paginada com
`itens`, `total`, `pagina`, `paginas`. Permissão: autenticado (qualquer perfil). Sem
auditoria (leitura de catálogo). Listagem filtra por `unidade_id IN (unidades_autorizadas)`.

#### `GET /api/termos-consentimento/{termo_id}`

Detalhe de um modelo (metadados e conteúdo da versão atual via junção com
`versoes_termos_consentimento`). Permissão: autenticado (qualquer perfil, com isolamento
por unidade; 403/404 se a unidade não for autorizada).

#### `PATCH /api/termos-consentimento/{termo_id}`

Edita um modelo: cria nova versão imutável e atualiza `versao_atual_id`. Corpo: campos
opcionais de `categoria`, `numero_versao`, `titulo`, `conteudo`, `ativo`. Permissão:
`exige_perfil("admin", "recepcion", "profissional")` com isolamento por unidade. Audita
`termo.editar`.

#### `POST /api/termos-consentimento/{termo_id}/ativar`

Ativa o modelo. Permissão: `exige_perfil("admin", "recepcion", "profissional")` com
isolamento por unidade. Audita `termo.ativar`.

#### `POST /api/termos-consentimento/{termo_id}/desativar`

Desativa o modelo. Permissão: `exige_perfil("admin", "recepcion", "profissional")` com
isolamento por unidade. Audita `termo.desativar`.

### Disponibilização e aceite

#### `POST /api/termos-consentimento/disponibilizar`

Disponibiliza um termo a um paciente. Corpo: `termo_id`, `paciente_id`, `data_expiracao`.
O campo `unidade_id` **não** é enviado pelo frontend: é preenchido exclusivamente pelo
backend, herdando `termos_consentimento.unidade_id`. Valida que o termo está ativo, que
o usuário tem acesso à unidade do termo, que o paciente existe e é `perfil = 'paciente'`,
que o paciente possui pelo menos uma consulta na unidade do termo (vínculo paciente↔unidade
via `Consulta`), e que não existe solicitação `pendente` para o mesmo paciente e versão
(se existir → 409). Gera token seguro, armazena o hash, cria solicitação com status
`pendente` e `unidade_id` herdada do termo. Resposta 201: inclui o token (apenas nesta
resposta; depois só o hash é armazenado). Permissão:
`exige_perfil("admin", "recepcion", "profissional")` com isolamento por unidade. Audita
`termo.disponibilizar`.

#### `GET /api/termos-consentimento/aceitar/{token}`

Leitura pública do conteúdo da versão preservada do termo via token. Devolve o conteúdo e
metadados (sem exigir autenticação). Token inválido/expirado → 404. Sem auditoria
(leitura pública). Antes de servir, verifica expiração preguiçosa.

#### `POST /api/termos-consentimento/aceitar/{token}`

Paciente aceita o termo. Corpo: `nome_declarado`. Atualização atômica: `status =
aceito`, `data_resposta = agora`, IP, user-agent. Token inválido/expirado/já usado →
404/409. Quando o paciente está autenticado, confere que a solicitação é do próprio
paciente. Audita `termo.aceitar`.

#### `POST /api/termos-consentimento/recusar/{token}`

Paciente recusa o termo. Mesmo comportamento do aceite, com `status = recusado`.
Audita `termo.recusar`.

#### `GET /api/termos-consentimento/minhas-solicitacoes`

Paciente lista suas solicitações de aceite. Query: `status` (opcional), `pagina`,
`por_pagina`. Resposta paginada com status, categoria, título, versão, data.
Permissão: `exige_perfil("paciente")`, apenas o próprio paciente.

#### `GET /api/prontuario/pacientes/{paciente_id}/termos`

Lista termos de consentimento do paciente no contexto do PEP. Inclui situação,
categoria, título, versão e link para PDF do termo aceito. Query: `status` (opcional),
`pagina`, `por_pagina`. Permissão: `exige_perfil("paciente", "profissional")` com política
de visibilidade do PEP e isolamento por unidade.

#### `GET /api/termos-consentimento/solicitacoes/{solicitacao_id}/pdf`

Gera e devolve o PDF do termo aceito a partir da versão preservada (`versao_termo_id`),
com dados de evidência (reportlab). Permissão: `exige_perfil("paciente", "profissional")`
com isolamento de paciente.

Total de endpoints: **13** (6 de gestão de modelos, 4 de disponibilização/aceite/recusa,
3 de paciente: listagem própria, prontuário e PDF — contados como endpoints distintos
no router).

## 13. Estratégia de geração e armazenamento de PDF

A biblioteca `reportlab==4.2.5` já está em `requirements.txt` e será usada para gerar o
PDF do termo aceito, sob demanda, sem armazenamento persistente. O PDF é sempre gerado a
partir da versão preservada referenciada por `solicitacoes_aceite.versao_termo_id`
(`versoes_termos_consentimento.titulo`, `.categoria`, `.conteudo`, `.numero_versao`),
nunca do conteúdo mutável do modelo atual. O PDF inclui:

- Título, categoria e versão do termo (da versão preservada)
- Conteúdo do termo apresentado ao paciente (da versão preservada)
- Dados de evidência: paciente (nome declarado), data/hora da resposta (fuso local
  configurado via `FUSO_LOCAL` / `APP_TIMEZONE`), IP, user-agent, versão do termo
- Não armazena o PDF; é gerado a cada requisição de download.

## 14. Expiração preguiçosa

Quais operações fazem a verificação e atualização de solicitações expiradas:

- `GET /api/termos-consentimento/aceitar/{token}` — antes de servir o conteúdo, verifica
  se `data_expiracao < agora` e `status = 'pendente'`; se sim, transição para `expirado`.
- `POST /api/termos-consentimento/aceitar/{token}` — antes de aplicar o aceite, verifica
  expiração; se expirado, retorna 404 (não aceita).
- `POST /api/termos-consentimento/recusar/{token}` — antes de aplicar a recusa, verifica
  expiração; se expirado, retorna 404 (não recusa).
- `GET /api/termos-consentimento/minhas-solicitacoes` — expiração verificada na consulta
  para exibir o status correto (atualização preguiçosa no `SELECT` ou em leitura prévia).
- `GET /api/prontuario/pacientes/{paciente_id}/termos` — mesma verificação para exibição.

Mudança de `pendente` para `expirado`:

```sql
UPDATE solicitacoes_aceite
SET status = 'expirado'
WHERE id = :solicitacao_id
  AND status = 'pendente'
  AND data_expiracao < :agora_utc;
```

A atualização é atômica e condicional ao status atual (`status = 'pendente'`), impedindo
que duas transações concorrentes transicionem a mesma solicitação. O evento `termo.expirar`
é registrado na mesma transação, somente quando `rowcount > 0` (a atualização efetivamente
ocorreu), evitando duplicação.

**Prevenção de solicitações pendentes duplicadas:** além do `UPDATE` condicional na
disponibilização, o índice único parcial
`uq_solicitacao_pendente_por_paciente_versao (paciente_id, versao_termo_id) WHERE status = 'pendente'`
garante no nível do banco de dados que não coexistam duas solicitações `pendente` para o
mesmo paciente e versão, mesmo sob concorrência.

## 15. Estratégia de testes

- **Backend**: testes de cada endpoint (201, 400, 401, 403, 404, 409), testes de regras de
  negócio (token inválido, expiração, uso único, isolamento de paciente, imutabilidade de
  versão, isolamento por unidade, atualização atômica, expiração preguiçosa), teste de
  migração Alembic (upgrade/downgrade), testes de auditoria (eventos registrados na mesma
  transação, detalhes sem conteúdo do termo nem IP/user-agent, `termo.expirar` uma única
  vez), teste de geração de PDF a partir da versão preservada.
- **Frontend**: testes de fluxo de cadastro/edição de modelo, disponibilização, leitura e
  aceite via link, histórico no prontuário com filtro por status, estados de
  carregamento/erro/vazio.

## 16. Critérios de aceitação verificáveis

1. Usuário autorizado cadastra um modelo de termo com versão inicial (201); o modelo aparece
   na listagem com título, categoria, versão e situação ativa.
2. Edição de modelo cria nova versão imutável; a versão anterior permanece vinculada a
   aceites já registrados; o PDF é gerado a partir da versão preservada.
3. Somente modelos ativos podem ser disponibilizados a pacientes.
4. Disponibilização gera um token seguro; o token é devolvido apenas na resposta da criação
   e armazenado como hash no banco.
5. Paciente acessa o conteúdo do termo via token (sem autenticação); token inválido ou
   expirado → 404.
6. Paciente aceita o termo informando nome completo (200); o status passa para `aceito`,
   `data_resposta` é preenchido e o token não pode ser reutilizado para alterar a decisão.
7. Paciente recusa o termo; o status passa para `recusado`.
8. Link expirado → status `expirado` (estado final); ação de aceite/recusa → 404; um novo
   link cria nova solicitação sem alterar o histórico da expirada.
9. Já existe solicitação `pendente` para o mesmo paciente e versão → nova disponibilização
   retorna 409.
10. Token de outro paciente → 404 (isolamento).
11. Situação do termo aparece no prontuário do paciente (`pendente`, `aceito`, `recusado`,
    `expirado`) com filtro por `status`.
12. PDF do termo aceito é gerado com conteúdo da versão preservada (título, categoria,
    conteúdo, número da versão) e dados de evidência.
13. Eventos `termo.criar`, `termo.editar`, `termo.ativar`, `termo.desativar`,
    `termo.disponibilizar`, `termo.aceitar`, `termo.recusar` e `termo.expirar` são
    registrados na trilha de auditoria, na mesma transação, com detalhes sem conteúdo do
    termo nem IP/user-agent; `termo.expirar` ocorre uma única vez por solicitação.
14. A migração Alembic cria as três tabelas e o downgrade as remove; testes de migração
    existentes continuam passando.
15. Isolamento por unidade: usuário de recepção só vê modelos e solicitações de suas
    unidades vinculadas; admin vê todas.
16. Disponibilização valida vínculo paciente↔unidade via `Consulta`: paciente sem consulta
    na unidade do termo não pode receber termos naquela unidade.
17. Frontend: fluxo completo de cadastro, disponibilização, leitura e aceite via link;
    prontuário exibe a seção de termos com filtro por situação.

Critérios 1–16: testes de backend (incluindo migração e auditoria). Critério 17: testes de
frontend.

## 17. Riscos, limitações e decisões técnicas

- **Aceite eletrônico simples:** não equivale a assinatura qualificada com certificado
  digital; não há promessa de validade jurídica absoluta. O nome declarado pelo paciente
  não é validado contra documento oficial.
- **Token como credencial de posse:** quem detém o token pode realizar o aceite/recusa. Não
  há mecanismo para identificar o paciente detentor do token sem autenticação adicional.
- **Entrega do link fora do sistema:** o módulo gera o token, mas o envio ao paciente
  (e-mail, WhatsApp, impresso) é feito por meios externos.
- **PDF não armazenado:** gerado sob demanda a partir da versão preservada; se o conteúdo do
  termo mudar, o PDF reflete a versão aceita (preservada na solicitação).
- **Token de uso único para ação:** após aceite/recusa, o link não permite alterar a
  decisão, mas a leitura permanece acessível até a expiração.
- **Expiração preguiçosa:** `expirado` é atualizado durante consultas e operações (não há
  rotina agendada neste MVP); o evento de auditoria é registrado uma única vez.
- **Sem renovação automática:** quando um termo é atualizado (nova versão), os pacientes
  com aceite na versão anterior não são notificados automaticamente (fica para evolução).
- **Armazenamento em PostgreSQL:** conteúdo de texto (não binário) tem impacto menor que
  documentos com arquivo; não há necessidade de object storage no MVP.
- **Isolamento por unidade:** `unidade_id` é adicionado a `termos_consentimento` e
  `solicitacoes_aceite`. `solicitacoes_aceite.unidade_id` é preenchida exclusivamente pelo
  backend, herdando `termos_consentimento.unidade_id`. Unidades autorizadas são obtidas
  via `recepcao_unidade` (recepção) e `profissional_unidade` (profissional, usando
  `Profissional.usuario_id = usuario.id`); admin tem todas. A validação de disponibilização
  também confere o vínculo paciente↔unidade via `Consulta`. Nenhum desses mecanismos altera
  as regras globais de autorização existentes.

## 18. Melhorias para versões futuras

- Assinatura eletrônica qualificada com certificado digital.
- Envio automático do link por e-mail (integração com `notificacoes`).
- Notificação automática de novo aceite quando o termo é atualizado.
- Fluxo de reaceite para nova versão.
- Assinatura por representante legal.
- Armazenamento do PDF gerado para auditoria futura.
- Object storage para anexos de termos.
- Relatório de conformidade de termos por clínica.
- Rotina agendada de expiração de links.
