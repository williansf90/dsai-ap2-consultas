# Gestão de Documentos e Exames no Prontuário Eletrônico — MVP (2026-11-29)

Anexos do prontuário eletrônico: o paciente envia documentos (exames, laudos,
encaminhamentos, receitas externas e outros) para o próprio prontuário, opcionalmente
vinculados a uma consulta; profissionais autorizados visualizam e baixam no PEP sob a
política de visibilidade existente; recepção e admin não recebem acesso a conteúdo clínico.
Complementa (sem alterar) `SPEC/2026-11-29-prontuario-eletronico.md` (política de
visibilidade reutilizada), `SPEC/2026-11-29-anamnese-pre-consulta.md` e
`SPEC/2026-11-28-trilha-de-auditoria.md` (novos eventos auditados).

## 1. Objetivo

Permitir que o paciente anexe arquivos (PDF, JPG, JPEG e PNG, até 10 MB) ao seu prontuário,
organizados por categoria, título e data, com associação opcional a uma consulta própria; e
que profissionais com autorização clínica sobre o paciente vejam a lista e baixem os
arquivos no prontuário eletrônico — tudo auditado na trilha existente, sem conteúdo clínico
nos logs.

## 2. Escopo

### Incluído

- Envio de documento pelo paciente (um arquivo por requisição), com título, categoria e
  associação opcional a uma consulta própria.
- Categorias iniciais: `exames`, `laudos`, `encaminhamentos`, `receitas_externas` e `outros`.
- Listagem por paciente com filtro por categoria e paginação no banco.
- Download do arquivo com MIME e nome corretos.
- Validação de MIME real (assinatura do conteúdo), extensão, tamanho e conteúdo não vazio.
- Visualização e download no PEP por profissionais autorizados; auditoria das operações.
- Estados de vazio, carregamento, sucesso e erro na interface.

### Fora do escopo (ficam para evolução, sem alterar specs históricas)

- Envio de documentos por profissional, recepção ou admin (neste MVP, só o paciente envia;
  os demais perfis não têm rota de escrita).
- Editar ou excluir documentos (o módulo é imutável depois do envio; não há rotas
  PATCH/DELETE).
- Pré-visualização inline (imagens/PDF) no navegador; apenas download.
- OCR, indexação do conteúdo, análise ou validação clínica dos arquivos.
- Armazenamento em object storage (S3-compatível), retenção/expurgo e exportação.
- Consentimento formal LGPD e múltiplos arquivos por requisição.

## 3. Regras de negócio

- **RN1 — Identificação pela sessão.** Paciente e profissional são identificados
  exclusivamente pela sessão autenticada; nenhum `paciente_id` ou `consulta_id` vindo do
  cliente define propriedade. Documento de outro paciente é indistinguível de inexistente
  para o paciente (404).
- **RN2 — Envio exclusivo do paciente.** `POST` com `multipart/form-data`:
  `arquivo` (obrigatório), `titulo` (obrigatório, não vazio após `strip`, máx. 200),
  `categoria` (obrigatória, uma das cinco) e `consulta_id` (opcional). `consulta_id` deve
  ser de consulta do próprio paciente (404 caso contrário — isolamento). Não há janela por
  status: qualquer consulta própria (inclusive passada ou cancelada) pode receber
  documento.
- **RN3 — Validação do arquivo.** Extensão em `.pdf`, `.jpg`, `.jpeg` ou `.png`; a
  assinatura do conteúdo (magic bytes) deve identificar PDF, JPEG ou PNG e ser consistente
  com a extensão; arquivo vazio ou acima de 10 MB (10.485.760 bytes) é recusado. Qualquer
  violação → 422 com mensagem em português e nada é gravado. O `Content-Type` declarado
  pelo cliente é ignorado (não confiável): o MIME gravado é o da assinatura do conteúdo.
- **RN4 — Nome e identificadores seguros.** O nome enviado nunca é usado como caminho ou
  identificador; o identificador é o `id` do banco. Guarda-se apenas uma versão sanitizada
  do nome (basename, sem caracteres de controle, máx. 255) para o cabeçalho do download.
- **RN5 — Autorização de leitura.** Paciente: somente documentos próprios (404 de outro).
  Profissional: documento vinculado a consulta → `anotacao_autorizada()` daquela consulta
  (reutilizada do módulo de atendimento, sem duplicar a política); documento geral (sem
  consulta) → o profissional tem ao menos uma consulta do paciente em que
  `anotacao_autorizada()` é verdadeira. Recepção e admin → 403 em todos os endpoints do
  módulo; sem autenticação → 401.
- **RN6 — Listagem.** `GET` por paciente: o paciente vê todos os seus documentos; o
  profissional vê apenas os autorizados (subconjunto; o `total` reflete apenas o que ele
  pode ver; não há como distinguir "sem documentos" de "sem autorização" pela resposta).
  Ordenação `criado_em` desc, `id` desc; filtro opcional por `categoria`; paginação no banco
  com o padrão do projeto (`pagina` 1, `por_pagina` 10, máximo 50). **O conteúdo nunca é
  carregado na listagem** (a coluna `conteudo` fica fora da consulta SQL).
- **RN7 — Download.** `GET` do arquivo: `Content-Type` com o MIME gravado,
  `Content-Disposition` com nome sanitizado (fallback ASCII `filename` + `filename*` em
  UTF-8, RFC 5987) e `Content-Length`. Paciente de outro documento → 404; profissional sem
  autorização → 403.
- **RN8 — Imutabilidade.** Documentos não são editados nem excluídos por nenhum perfil;
  rotas de escrita além do `POST` de envio não existem (405 natural do framework).
- **RN9 — Auditoria sem conteúdo clínico.** Operações registradas na trilha existente, na
  mesma transação, com detalhes objetivos: ids, categoria, tamanho e MIME. **Nunca** o
  conteúdo do arquivo nem o nome do arquivo (o nome pode conter dado sensível).
- **RN10 — Integridade transacional.** Envio grava o documento e a auditoria na mesma
  transação; falha → rollback completo (sem escrita parcial e sem registro de auditoria).
  Leitura do profissional grava a auditoria na mesma transação do pedido (padrão do
  prontuário).

## 4. Modelo de dados

Tabela `documentos` (migração Alembic com downgrade):

| Coluna | Tipo | Observações |
|---|---|---|
| `id` | integer PK | identificador seguro do documento |
| `paciente_id` | FK `usuarios.id`, indexada | proprietário (sempre a sessão) |
| `consulta_id` | FK `consultas.id` ON DELETE SET NULL, nullable, indexada | associação opcional |
| `titulo` | string(200) | CHECK `char_length(titulo) >= 1` (após strip, no código) |
| `categoria` | string(30) | CHECK `IN ('exames','laudos','encaminhamentos','receitas_externas','outros')` |
| `nome_arquivo` | string(255) | nome original sanitizado, só para o download |
| `mime` | string(30) | CHECK `IN ('application/pdf','image/jpeg','image/png')` |
| `tamanho` | integer | CHECK `tamanho BETWEEN 1 AND 10485760` |
| `conteudo` | BYTEA | conteúdo binário; nunca em listagens |
| `enviado_por_id` | FK `usuarios.id` | sempre o paciente da sessão |
| `criado_em` | timestamp com fuso | `now()` do banco, indexado |

Índices: `paciente_id`, `consulta_id`, `criado_em` (desc).

## 5. Armazenamento (decisão documentada)

A infraestrutura existente não tem armazenamento de objetos: `render.yaml` configura apenas
o banco PostgreSQL (`marcaconsulta-db`, plano free) e o serviço web; `docker-compose.yml`
sobe apenas o PostgreSQL; não há bucket, credencial ou serviço externo configurado em
`.env.example`. O disco do Render é efêmero — arquivos em disco local seriam perdidos a
cada deploy (proibido pelo escopo).

**Decisão do MVP: conteúdo binário no PostgreSQL** (`documentos.conteudo` BYTEA), com
limite de 10 MB por arquivo. Mitigações de impacto na base: (1) listagens nunca selecionam
`conteudo` (RN6); (2) download carrega um documento por vez; (3) limite de 10 MB impede
linhas gigantes (o PostgreSQL usa TOAST para valores grandes). O custo aceito é o
crescimento do banco/backups sem deduplicação. **Evolução prevista**: trocar a coluna por
uma referência a object storage S3-compatível, mantendo o contrato do módulo (endpoints,
autorização e auditoria inalterados). Não são criadas credenciais, serviços externos nem
configurações de produção novas; `python-multipart` é adicionado ao `requirements.txt`
(necessário para `multipart/form-data` no FastAPI) e o `.env.example` não muda.

## 6. Backend — módulo `documentos`

Estrutura padrão: `app/documentos/{models,schemas,service,router}.py`.

### `POST /api/documentos` — paciente

`multipart/form-data`: `arquivo` (UploadFile), `titulo`, `categoria`, `consulta_id`
(opcional). Resposta 201: o documento (RN2/RN3/RN4). 404 se a consulta não é do paciente;
422 nas validações (título vazio ou acima de 200, categoria inválida, extensão não
permitida, assinatura do conteúdo incompatível com a extensão, arquivo vazio ou acima de
10 MB). Audita `documento.enviar`.

### `GET /api/documentos/paciente/{paciente_id}` — paciente ou profissional

Query string: `categoria` (opcional), `pagina` (padrão 1) e `por_pagina` (padrão 10,
máx. 50). Paciente: só o próprio (404 caso contrário). Profissional: apenas documentos
autorizados (RN5/RN6); paciente inexistente ou que não é paciente → 404. Cada GET de
profissional audita `documento.consultar`.

Resposta:

```
{
  "paciente": { "id", "nome" },
  "itens": [ { "id", "titulo", "categoria", "mime", "tamanho", "nome_arquivo",
               "criado_em",
               "consulta": { "id", "inicio", "status" } | null } ],
  "total", "pagina", "paginas"
}
```

### `GET /api/documentos/{documento_id}/arquivo` — paciente ou profissional

Download (RN7). Paciente de outro documento → 404; profissional sem autorização → 403.
Cada download de profissional audita `documento.baixar`; download do próprio paciente não
é auditado (leituras do paciente não geram auditoria em nenhum módulo).

Permissões: sem autenticação → 401; recepção e admin → 403 nos três endpoints. O módulo
ignora qualquer identificação de paciente vinda do corpo da requisição (RN1). Não há rotas
PUT/PATCH/DELETE.

## 7. Auditoria (integração)

Novos eventos na trilha existente (sem alterar a spec de auditoria):

| Operação | Ação registrada | Entidade | Unidade relacionada | Responsável |
|---|---|---|---|---|
| Envio de documento | `documento.enviar` | `documento` | unidade da consulta (ou —) | paciente |
| Listagem dos documentos do paciente | `documento.consultar` | `paciente` | — | profissional |
| Download de documento | `documento.baixar` | `documento` | unidade da consulta (ou —) | profissional |

`detalhes`: envio `{paciente_id, consulta_id?, categoria, tamanho, mime}`; listagem
`{paciente_id, profissional_id, total}`; download `{paciente_id, profissional_id,
consulta_id?, categoria, tamanho, mime}`. Sem conteúdo e sem nome de arquivo (RN9).
A tela de Auditoria ganha os rótulos dos novos eventos e da entidade `documento`.

## 8. Frontend

### Paciente — `/documentos` ("Meus documentos", perfil paciente)

- Item "Meus documentos" no menu do paciente (sem mudanças nos menus dos demais perfis).
- Formulário de envio: seleção de arquivo (`accept=".pdf,.jpg,.jpeg,.png"`), título,
  categoria (select com as cinco) e consulta opcional (select com as consultas próprias de
  Minhas Consultas); validação no cliente (arquivo obrigatório, extensão permitida,
  tamanho ≤ 10 MB) e exibição dos erros da API; mensagem de sucesso após o envio
  (`role="status"`).
- Lista dos documentos (mais recente primeiro) com categoria (rótulo em português),
  título, data (`America/Sao_Paulo`), tamanho, consulta vinculada (data e status com o
  badge padrão) e botão "Baixar"; filtro por categoria e paginação com o componente
  padronizado.
- Estados: carregamento (Spinner), erro, vazio (EstadoVazio) e sucesso do envio.
- Download reutiliza o fluxo autenticado (`apiDownload`).

### Profissional — seção "Documentos" no prontuário (`/prontuario/pacientes/:pacienteId`)

- Seção na página do prontuário com a lista dos documentos autorizados (RN5/RN6): categoria,
  título, data, tamanho, consulta vinculada e botão "Baixar".
- Estados: carregamento, erro e vazio ("Nenhum documento disponível para você neste
  prontuário."). A página do prontuário continua funcionando para os demais perfis e sem
  alterar o histórico de atendimentos.

Design system atual, responsividade e acessibilidade (labels, `role="alert"`,
`role="status"`). Rótulos das categorias: Exames, Laudos, Encaminhamentos, Receitas
externas e Outros.

## 9. Critérios de aceitação

1. Paciente envia PDF/JPG/JPEG/PNG de até 10 MB com título e categoria (201); o documento
   aparece na listagem com título, categoria, MIME real, tamanho e data corretos; o
   `Content-Type` declarado pelo cliente não altera o MIME gravado.
2. Extensão não permitida, assinatura do conteúdo incompatível com a extensão, arquivo
   vazio ou acima de 10 MB → 422 com mensagem em português e nenhum registro gravado.
3. `consulta_id` opcional: de consulta própria vincula o documento (o item traz a consulta);
   consulta de outro paciente ou inexistente → 404; sem `consulta_id`, o documento fica
   geral.
4. Paciente lista e baixa apenas os próprios documentos; documento de outro paciente → 404
   em listagem e download; recepção e admin → 403 em todos os endpoints; sem autenticação
   → 401.
5. Profissional lista apenas documentos autorizados (vinculado → `anotacao_autorizada()`
   da consulta; geral → existe consulta autorizada do paciente); download de documento sem
   autorização → 403; paciente inexistente ou que não é paciente → 404; o total da listagem
   reflete apenas o autorizado.
6. Listagem paginada no banco (limit/offset, `por_pagina` máximo 50), do mais recente para
   o mais antigo, com filtro por categoria; a coluna `conteudo` não participa da consulta
   de listagem.
7. Documentos são imutáveis: nenhuma rota de edição/exclusão existe (405).
8. Eventos `documento.enviar`, `documento.consultar` e `documento.baixar` são registrados
   na trilha existente, na mesma transação, com detalhes sem conteúdo e sem nome de
   arquivo; falha no envio → rollback sem registro parcial; leitura/download do próprio
   paciente não gera auditoria.
9. A migração Alembic cria a tabela com checks (categoria, MIME, tamanho, título) e índices,
   e o downgrade a remove; os testes de migração existentes continuam passando.
10. A página `/documentos` (paciente) tem envio com validação no cliente e erros da API,
    mensagem de sucesso, lista com filtro por categoria, paginação, download e estados de
    carregamento/erro/vazio; o menu do paciente inclui "Meus documentos".
11. O prontuário do profissional mostra a seção de documentos autorizados com download e
    estados de carregamento/erro/vazio; menus e permissões de outros perfis não mudam.

Critérios 1–9: testes de backend (incluindo migração e auditoria). Critérios 10–11: testes
de frontend.
