# Faturamento de Convênios, TISS, Glosas e Recursos

**Arquivo:** `SPEC/2026-11-30-faturamento-convenios-tiss-glosas-recursos.md`
**Data:** 30/11/2026
**Módulo:** `faturamento`
**Status:** em elaboração

---

## 1. Objetivos

Implementar, no MarcaConsulta, um módulo completo de gestão do ciclo de faturamento de convênios médicos, com suporte estruturado ao padrão TISS (Troca de Informação de Saúde Suplementar) da ANS. O módulo permite que clínicas:

- Cadastrem e versionem tabelas de honorários contratados com operadoras.
- Solicitem autorizações de procedimentos e registrem as respostas das operadoras.
- Gerem guias de faturamento a partir de atendimentos efetivamente realizados.
- Agrupem guias em lotes por operadora e competência.
- Gerem arquivos XML compatíveis com o padrão TISS para exportação.
- Importem retornos e demonstrativos das operadoras.
- Registrem glosas, preparem e enviem recursos, e acompanhem a recuperação financeira.
- Conciliem recebimentos com o financeiro existente, sem duplicar lançamentos.
- Visualizem indicadores de produção, faturamento, glosas, recuperação e recebimentos.

---

## 2. Problemas que resolve

Hoje o MarcaConsulta registra consultas, atendimentos e pagamentos particulares, mas não possui:

- vinculação estruturada entre atendimento realizado e cobrança ao convênio;
- controle de autorizações de procedimentos exigidas pelas operadoras;
- geração de guias de faturamento nem arquivos TISS para transmissão;
- registro de glosas e fluxo de recursos de recuperação;
- conciliação de recebimentos de convênio com o financeiro existente.

Sem isso, clínicas que trabalham com convênios não conseguem faturar, acompanhar recebíveis nem recuperar valores glosados de forma rastreável dentro do sistema.

---

## 3. Referência do padrão TISS

Consultada em 30/11/2026 na página oficial:

https://www.gov.br/ans/pt-br/assuntos/prestadores/padrao-para-troca-de-informacao-de-saude-suplementar-2013-tiss/padrao-tiss-setembro-2026

| Componente | Versão de referência |
|---|---|
| Organizacional | 202609 |
| Conteúdo e estrutura | 202511 |
| Representação de Conceitos em Saúde / TUSS | 202609 |
| Segurança e privacidade | 202511 |
| Comunicação | 04.03.00 e 01.06.00 |

**Fontes:** arquivos oficiais de conteúdo e estrutura, tabelas auxiliares e esquemas XSD da ANS. Os nomes de mensagens, tipos de guia, campos XML, enums, namespaces e regras de preenchimento são obtidos dos arquivos oficiais; nada é inventado.

**Escopo de conformidade:** o módulo implementa geração e leitura de arquivos TISS para os tipos de guia dentro do escopo desta spec (consulta e SP/SADT). Não se afirma conformidade integral com o TISS enquanto todas as mensagens do padrão não estejam implementadas.

**Transmissão:** não há transmissão automática fictícia para operadoras. Na ausência de API, endpoint, credenciais e documentação oficial de uma operadora, a transmissão é feita por exportação/importação de arquivos, com registro de protocolo e acompanhamento manual.

**Versionamento:** a arquitetura do motor TISS é versionada por componente (`app/faturamento/tiss/versions.py`), de forma que uma atualização futura do padrão não exija reescrever todo o módulo.

---

## 4. Arquitetura

O módulo segue a organização do projeto (`src/backend/app/<modulo>/{models,schemas,service,router}.py`) com submódulos para os domínios complexos:

```
src/backend/app/faturamento/
    __init__.py
    models.py          # entidades SQLAlchemy
    schemas.py         # schemas Pydantic
    service.py         # tabelas de honorários, catálogo TUSS
    router.py          # endpoints REST
    permissions.py     # resolução de permissão no backend
    constants.py       # códigos e limites de domínio
    enums.py           # tipos de guia, status, glosa, recurso

    autorizacoes/
        models.py, schemas.py, service.py
    guias/
        models.py, schemas.py, service.py
    lotes/
        models.py, schemas.py, service.py
    glosas/
        models.py, schemas.py, service.py
    recursos/
        models.py, schemas.py, service.py
    conciliacao/
        models.py, schemas.py, service.py
    relatorios/
        schemas.py, service.py
    tiss/
        __init__.py
        versions.py        # versões suportadas por componente
        catalogos.py       # códigos TUSS, operadoras
        xml_builder.py     # construção de XML TISS
        xml_parser.py      # leitura de retornos/demonstrativos
        xml_validator.py   # validação de estrutura e regras
        xml_security.py    # proteção contra uploads maliciosos (XXE, DTD, tamanho)
```

**Arquitetura do módulo (Mermaid):**

```mermaid
graph TD
    API[API REST /api/faturamento] --> Router[router.py]
    Router --> Perm[permissions.py]
    Router --> Serv[service.py + subdomínios]
    Serv --> Models[models.py / SQLAlchemy]
    Models --> DB[(PostgreSQL)]
    Serv --> Auditoria[app/auditoria service]
    Serv --> TISS[tiss/ motor XML]
    TISS --> Builder[xml_builder.py]
    TISS --> Parser[xml_parser.py]
    TISS --> Validator[xml_validator.py]
    TISS --> Security[xml_security.py]
    TISS --> Versions[versions.py]
    TISS --> Catalogos[catalogos.py]
    Serv --> Convenios[app/convenios: Convenio, Plano, Carteirinha]
    Serv --> Agendamento[app/agendamento: Consulta]
    Serv --> Atendimento[app/atendimento: consulta realizada]
    Serv --> Financeiro[app/repasses, app/convenios.Pagamento]
    Frontend[src/features/faturamento/] <--> API
```

**Diagrama de camadas:** HTTP (router) → Negócio (service) → Persistência (models/SQLAlchemy) → Banco (PostgreSQL). O motor TISS é um subsistema isolado, versionado, consumido pelos serviços de guias e lotes.

---

## 5. Entidades e relacionamentos

Todas as tabelas são prefixadas com `faturamento_` e incluem `clinic_id` (isolamento por clínica) quando aplicável, `criado_em` e `atualizado_em` em UTC, e campos de auditoria.

### 5.1 `faturamento_tabelas_honorario`

Tabela de valores contratados entre clínica e operadora/plano.

- `id` (PK), `clinic_id`, `convenio_id`, `plano_id`, `unidade_id` (opcional), `nome`, `versao`, `vigencia_inicial`, `vigencia_final`, `ativo`, `criado_em`, `atualizado_em`
- Um registro histórico não é alterado: ao mudar um valor, encerra-se a vigência da antiga e cria-se uma nova versão.

### 5.2 `faturamento_item_honorario`

Valor negociado de um procedimento dentro de uma tabela.

- `id` (PK), `tabela_honorario_id`, `codigo_tuss`, `descricao`, `valor_centavos`, `quantidade_maxima`, `limite_periodo_dias`, `aplica_plano`, `aplica_profissional`, `aplica_unidade`, `aplica_especialidade`, `ativo`

### 5.3 `faturamento_catalogo_tuss`

Catálogo de procedimentos TUSS (importado de arquivos oficiais da ANS, nunca lista fictícia).

- `id` (PK), `codigo_tuss`, `descricao`, `grupo`, `subgrupo`, `versao_origem`, `vigencia_inicial`, `vigencia_final`, `status` (ativo/descontinuado), `criado_em`

### 5.4 `faturamento_autorizacao`

Solicitação de autorização de procedimento à operadora.

- `id` (PK), `clinic_id`, `numero_solicitacao` (identificador de solicitação), `convenio_id`, `plano_id`, `carteirinha_id`, `paciente_id`, `profissional_solicitante_id`, `profissional_executante_id`, `consulta_id`, `status`, `protocolo`, `prazo_resposta`, `resposta_em`, `cancelado_em`, `expirado_em`, `criado_em`, `atualizado_em`

### 5.5 `faturamento_item_autorizacao`

Procedimentos solicitados em uma autorização.

- `id` (PK), `autorizacao_id`, `codigo_tuss`, `descricao`, `quantidade`, `valor_solicitado_centavos`, `status_item`

### 5.6 `faturamento_guia`

Guia de faturamento.

- `id` (PK), `clinic_id`, `numero_guia`, `convenio_id`, `plano_id`, `carteirinha_id`, `paciente_id`, `profissional_solicitante_id`, `profissional_executante_id`, `consulta_id`, `autorizacao_id`, `tipo_guia` (consulta / SP-SADT), `data_atendimento`, `data_emissao`, `situacao` (aberta / faturada / cancelada / transmissao), `valor_bruto_centavos`, `valor_aprovado_centavos`, `valor_glosado_centavos`, `cancelado_em`, `cancelado_por`, `motivo_cancelamento`, `criado_em`, `atualizado_em`

### 5.7 `faturamento_item_guia`

Itens faturáveis de uma guia.

- `id` (PK), `guia_id`, `codigo_tuss`, `descricao`, `versao_tabela`, `quantidade`, `valor_unitario_centavos`, `valor_total_centavos`, `valor_aprovado_centavos`, `valor_glosado_centavos`

### 5.8 `faturamento_lote`

Lote de guias por operadora e competência.

- `id` (PK), `clinic_id`, `numero_lote`, `convenio_id`, `unidade_id`, `competencia` (YYYY-MM), `status` (aberto / fechado / transmitido / aceito / rejeitado / reaberto), `total_guias`, `total_itens`, `valor_bruto_centavos`, `valor_aprovado_centavos`, `valor_glosado_centavos`, `tiss_versao`, `arquivo_transmissao`, `hash_arquivo`, `protocolo_envio`, `data_envio`, `data_retorno`, `aceite_em`, `rejeicao_motivo`, `fechado_em`, `reaberto_em`, `criado_em`, `atualizado_em`

### 5.9 `faturamento_guia_lote`

Associação guia ↔ lote.

- `id` (PK), `lote_id`, `guia_id`

### 5.10 `faturamento_glosa`

Glosa por guia e item.

- `id` (PK), `clinic_id`, `guia_id`, `item_guia_id`, `lote_id`, `tipo_glosa` (total / parcial), `valor_apresentado_centavos`, `valor_aprovado_centavos`, `valor_glosado_centavos`, `codigo_motivo`, `descricao_motivo`, `responsabilidade` (interna / externa), `responsavel_analise_id`, `data_recebimento`, `prazo_contestacao`, `status`, `decisao`, `observacoes`, `criado_em`, `atualizado_em`

### 5.11 `faturamento_recurso`

Recurso de glosa.

- `id` (PK), `clinic_id`, `glosa_id`, `guia_id`, `lote_id`, `protocolo`, `destinatario`, `data_envio`, `fundamentacao`, `valor_solicitado_centavos`, `valor_recuperado_centavos`, `saldo_glosado_centavos`, `status`, `decisao`, `data_decisao`, `responsavel_id`, `criado_em`, `atualizado_em`

### 5.12 `faturamento_recurso_anexo`

Documentos comprobatórios de um recurso.

- `id` (PK), `recurso_id`, `nome_arquivo`, `caminho_arquivo`, `hash_arquivo`, `tipo_mime`, `tamanho_bytes`, `criado_em`

### 5.13 `faturamento_recebimento`

Recebimento financeiro (conciliação).

- `id` (PK), `clinic_id`, `lote_id`, `demonstrativo_id`, `valor_recebido_centavos`, `data_recebimento`, `data_prevista`, `status` (conciliado / pendente / divergente / estornado), `diferenca_centavos`, `observacoes`, `criado_em`, `atualizado_em`

### 5.14 `faturamento_importacao_historico`

Histórico de processamento de arquivos TISS/retornos.

- `id` (PK), `clinic_id`, `tipo_arquivo`, `nome_arquivo`, `hash_arquivo`, `versao_layout`, `protocolo`, `status`, `registros_processados`, `registros_rejeitados`, `erros` (JSON), `processado_em`, `usuario_id`

### Relacionamentos

- `faturamento_tabelas_honorario` → `convenios.id`, `planos_convenio.id`, `unidades.id`
- `faturamento_item_honorario` → `faturamento_tabelas_honorario.id`
- `faturamento_autorizacao` → `convenios.id`, `planos_convenio.id`, `carteirinhas.id`, `usuarios.id`, `consultas.id`
- `faturamento_item_autorizacao` → `faturamento_autorizacao.id`
- `faturamento_guia` → `convenios.id`, `planos_convenio.id`, `carteirinhas.id`, `usuarios.id`, `consultas.id`, `faturamento_autorizacao.id`
- `faturamento_item_guia` → `faturamento_guia.id`
- `faturamento_lote` → `convenios.id`, `unidades.id`
- `faturamento_guia_lote` → `faturamento_lote.id`, `faturamento_guia.id`
- `faturamento_glosa` → `faturamento_guia.id`, `faturamento_item_guia.id`, `faturamento_lote.id`, `usuarios.id`
- `faturamento_recurso` → `faturamento_glosa.id`, `faturamento_guia.id`, `faturamento_lote.id`, `usuarios.id`
- `faturamento_recurso_anexo` → `faturamento_recurso.id`
- `faturamento_recebimento` → `faturamento_lote.id`

`clinic_id` é resolvido no backend a partir do usuário autenticado (nunca confiando no frontend).

---

## 6. Fluxo completo de faturamento

1. **Cadastro da tabela de honorários:** admin cadastra tabela vinculando convenio/plano/unidade, vigência e versão. Itens de procedimento com códigos TUSS e valores negociados.
2. **Consulta do catálogo TUSS:** profissional consulta códigos TUSS válidos (importados dos arquivos oficiais da ANS).
3. **Solicitação de autorização:** recepção/profissional cria autorização vinculando paciente, carteirinha, convenio, plano, profissional solicitante/executante, procedimentos, quantidades e justificativa.
4. **Resposta da operadora:** status da autorização é atualizado (autorizada / parcialmente autorizada / recusada / pendente documental), com protocolo e prazo.
5. **Atendimento:** paciente é atendido; consulta passa para status `realizada`.
6. **Geração de guia:** a partir do atendimento realizado, gera-se guia com itens faturáveis, valores históricos copiados da tabela de honorários vigente à época, e autorização associada quando necessária.
7. **Agrupamento em lote:** guias compatíveis (mesma operadora, competência, unidade) são agrupadas em lote; o lote é validado (elegibilidade, duplicidades, totais).
8. **Fechamento do lote:** fotografia imutável dos valores faturados; geração do arquivo XML TISS; exportação para download; registro do protocolo de envio manual.
9. **Importação do retorno:** demonstrativo de retorno da operadora é importado; guias/itens são atualizados com valores aprovados e glosados; justificativas registradas.
10. **Glosa:** itens glosados são registrados com motivo, responsabilidade e prazo de contestação.
11. **Recurso:** para glosas contestáveis, cria-se recurso com fundamentação e documentos comprobatórios; protocolo e prazo de envio controlados.
12. **Decisão do recurso:** aceito / parcialmente aceito / recusado; valor recuperado atualizado.
13. **Conciliação:** recebimentos são vinculados ao lote/demonstrativo; divergências identificadas; saldo em aberto calculado.
14. **Relatórios/dashboard:** indicadores de produção, faturamento, glosas, recuperação e recebimentos por período, operadora, profissional, unidade e especialidade.

---

## 7. Integrações com módulos existentes

- **Convênios (`app/convenios`):** reutiliza `Convenio`, `PlanoConvenio`, `Carteirinha`, `Pagamento`. Não duplica cadastro de operadoras, planos ou carteirinhas.
- **Pacientes:** `usuarios` com perfil `paciente`; a carteirinha já vincula paciente ↔ convênio ↔ plano.
- **Consultas/Atendimentos (`app/agendamento`, `app/atendimento`):** reutiliza `Consulta` (status `realizada` pré-requisito para faturamento, `forma_pagamento`, `carteirinha_id`). O faturamento não altera o prontuário clínico.
- **Profissionais/Unidades (`app/clinicas`):** reutiliza `Profissional`, `Unidade`, `Especialidade`.
- **Financeiro/Pagamentos/Repasses (`app/convenios.Pagamento`, `app/repasses`):** não cria segundo sistema de contas a receber; vincula recebimentos a lotes/demonstrativos. Repasse ao profissional segue as regras existentes (somente valores confirmados e conciliados).
- **Auditoria (`app/auditoria`):** todas as operações críticas gravam `RegistroAuditoria` na mesma transação.
- **Documentos (`app/documentos`):** anexos de recurso utilizam armazenamento existente, não público.

**Não é permitido:**
- Criar segundo cadastro de pacientes, convênios, consultas ou pagamentos.
- Faturar consulta duas vezes (idempotência por consulta + procedimento + operadora).
- Permitir que o faturamento altere o prontuário clínico.
- Usar dados fictícios em produção.

---

## 8. Regras financeiras

- Valores monetários são armazenados em `Numeric` (Decimal) — nunca `float`. Exibição em centavos para compatibilidade com o financeiro existente.
- Tabela de honorários é versionada temporalmente: alteração de valor encerra a vigência anterior e cria nova versão; guias já geradas preservam os valores históricos.
- Ao gerar guia, grava-se cópia histórica de código TUSS, descrição, versão da tabela, quantidade e valor unitário aplicado.
- Geração de guia idempotente: mesma consulta, procedimento e operadora não geram cobrança duplicada.
- Somente atendimentos `realizada` geram faturamento. Não fatura consultas `cancelada_paciente`, `cancelada_clinica`, `faltou` ou apenas `marcada`/`confirmada`.
- Recebimento só é registrado como recebido mediante evento confirmado e conciliado (não por envio ou aceite de lote).
- Um mesmo recebimento não gera múltiplos lançamentos financeiros (idempotência por identificador de origem).
- Saldo em aberto = valor faturado − valor aprovado − valor recebido.

---

## 9. Contratos e tabelas de valores

- Cadastro de tabelas de honorários com identificação de operadora, plano, clínica e unidade (quando o contrato suportar).
- Vigência inicial e final, versão da tabela, histórico de alterações, ativação e encerramento de vigência.
- Procedimentos vinculados a códigos TUSS, com valores negociados e valores específicos por plano, profissional, unidade ou especialidade quando o contrato suportar.
- Configuração de valores de consulta e procedimentos complementares.
- Regras de quantidade e limites por procedimento.
- Importação de tabelas a partir de CSV/XLSX com pré-visualização, validação de códigos, identificação de duplicados, relatório de divergências e histórico de importações.
- Importação e atualização do catálogo TUSS com base nos arquivos oficiais da ANS (reconhece versão de origem, valida layout, identifica novos/alterados/removidos, preserva histórico, relatório de inconsistências, transacional).

---

## 10. Guias TISS

Tipos de guia dentro do escopo inicial:
- **Guia de consulta**
- **Guia SP/SADT**

Cada guia contém: identificador interno, operadora, beneficiário, plano, carteirinha, paciente, clínica, unidade, profissional solicitante, profissional executante, consulta/atendimento de origem, autorização associada, data do atendimento, data de emissão, itens faturáveis (código TUSS, descrição, quantidade, valor unitário, valor total), dados exigidos pelo layout, situação de faturamento, histórico e documentos vinculados.

A geração automática usa apenas atendimentos efetivamente realizados. É idempotente. Permite edição enquanto o lote não estiver fechado; alterações em guias de lotes fechados/transmitidos usam fluxo de cancelamento, substituição ou complementação.

---

## 11. Autorizações

Estados modelados explicitamente:
- `rascunho`, `pendente_envio`, `enviada`, `em_analise`, `pendente_documentacao`, `autorizada`, `parcialmente_autorizada`, `recusada`, `cancelada`, `expirada`

O status da autorização é independente do status da guia e do atendimento.

Funcionalidades: criar solicitação, selecionar paciente/beneficiário, identificar operadora/plano, validar vigência da cobertura, selecionar profissionais, associar consulta/atendimento, selecionar procedimentos e quantidades, informar justificativas, anexar documentos, gerar identificador de solicitação, controlar prazos de resposta, registrar protocolo, status, autorização total/parcial, recusa, pendência documental, reenvio controlado, cancelamento, histórico completo.

Não bloqueia indiscriminadamente todos os atendimentos sem autorização; respeita regras e configurações do contrato.

Telas: fila de autorizações pendentes, aprovadas, recusadas e vencidas.

---

## 12. Lotes de faturamento

Criar lote, selecionar operadora e unidade prestadora, definir competência, adicionar/remover guias enquanto aberto, validar elegibilidade, identificar duplicidades, calcular totais (guias, itens, valor bruto), identificar inconsistências, exibir pendências, gerar prévia, fechar lote, gerar identificador, gerar arquivo de transmissão, registrar versão TISS e protocolo de envio, registrar aceite/rejeição, histórico de transmissão, reabertura somente quando permitida com auditoria.

O fechamento gera fotografia imutável. Filtros: operadora, competência, unidade, profissional, tipo de guia, situação, valor, data, número do lote. Dashboard de lotes pendentes, fechados, transmitidos, aceitos e rejeitados.

---

## 13. Geração de XML TISS

Responsabilidades do motor TISS (`app/faturamento/tiss/`):
- Gerar XML com estrutura compatível com os XSD oficiais suportados.
- Validar antes da exportação: namespaces, campos obrigatórios, tipos, formatos, datas, códigos de procedimentos, valores, coerência entre totais e itens, identificação de prestador e operadora, versão do componente.
- Produzir mensagens de erro compreensíveis.
- Geração de arquivo para download, importação de arquivos, pré-visualização, registro de hash do arquivo, registro da versão do layout, histórico de processamento, reprocessamento idempotente.

**Segurança (xml_security.py):**
- Bloqueio de XXE, entidades externas, DTDs não permitidos.
- Rejeição de XML malformado, arquivos excessivamente grandes, estruturas maliciosas e uploads incompatíveis.
- Arquivos brutos não armazenados em locais públicos.
- Dados clínicos completos não registrados em logs de erro.

Não se inventam layouts XML nem tags. A validação ocorre no backend. A versão de comunicação é escolhida de acordo com a configuração e compatibilidade documentadas para cada operadora (não aleatória).

---

## 14. Importação de retornos das operadoras

1. Receber arquivo.
2. Identificar tipo, versão, operadora.
3. Validar estrutura.
4. Identificar protocolo/lote de origem e validar associação com lote enviado.
5. Identificar guias e itens correspondentes.
6. Identificar valores apresentados, aprovados e glosados, justificativas e datas.
7. Identificar pagamentos/demonstrativos quando suportados.
8. Exibir prévia antes de confirmar.
9. Permitir conferência de inconsistências.
10. Aplicar atualizações em transação.
11. Registrar histórico de processamento.

Não se aplica retorno parcialmente inválido sem política explícita. O usuário sabe quais registros serão atualizados e quais rejeitados. Idempotência por hash, protocolo e identificadores externos: importação repetida não duplica recebíveis, pagamentos nem glosas.

---

## 15. Glosas

Registro de glosa total e parcial, com item faturado, valor apresentado, valor aprovado, valor glosado, código de motivo, descrição, tipo de glosa, responsabilidade (interna/externa), responsável pela análise, data de recebimento, prazo configurado para contestação, decisão, observações administrativas, documentos associados, histórico.

Classificação configurável de glosas (sem inventar códigos oficiais). Status:
- `recebida`, `em_analise`, `aguardando_documentacao`, `recurso_preparado`, `recurso_enviado`, `recurso_parcialmente_aceito`, `recurso_aceito`, `recurso_recusado`, `prazo_expirado`, `encerrada`

Prazo de contestação configurável a partir de contrato, operadora ou regra administrativa documentada. Não se inventa prazo legal genérico.

Indicadores por operadora, motivos recorrentes, valores recuperados e pendentes.

---

## 16. Recursos de glosa

Cada recurso permite: selecionar glosas elegíveis, identificar guia e lote originais, exibir motivo da glosa, informar fundamentação administrativa, associar documentos comprobatórios, gerar protocolo, registrar data de envio, destinatário, status, decisão, valor solicitado, valor recuperado, saldo ainda glosado, histórico e responsáveis.

Editor de recurso com modelos de texto reutilizáveis. Não se geram justificativas clínicas automaticamente nem se inventam informações sobre o atendimento. Dados clínicos somente por usuários autorizados e estritamente necessários.

Controle de prazo e fila prioritária para recursos próximos do vencimento.

Indicadores (dados reais do banco): total de glosas, total contestável, total em recurso, total recuperado, taxa de recuperação, motivos mais frequentes, operadoras com maior índice de glosa, tempo médio de resposta, recursos vencidos.

---

## 17. Conciliação financeira

Integração com o financeiro existente (não cria segundo sistema de contas a receber):
- Identificar valor faturado, reconhecido pela operadora, glosado, recebido e diferenças.
- Registrar recebimentos parciais e integrais.
- Relacionar pagamento ao lote, ao demonstrativo e às guias correspondentes.
- Registrar saldo em aberto, datas previstas e efetivas.
- Identificar recebimentos sem correspondência e duplicidade.
- Conciliar pagamentos e gerar demonstrativo de divergências.

Contabilização idempotente. Recebimento só é confirmado mediante evento conciliado. Preserva mecanismos atuais de caixa, pagamentos e repasses. Repasse ao profissional somente com base em valores confirmados, respeitando as regras existentes.

---

## 18. Permissões

Resolvidas no backend a partir do usuário autenticado (nunca confiando em IDs enviados pelo frontend). Perfis: `admin`, `recepcao`, `profissional`, `paciente`.

Isolamento por clínica e, quando aplicável, por unidade. Profissionais não veem valores financeiros de outras unidades ou clínicas sem autorização explícita.

Operações protegidas: cadastro de tabelas, autorizações, geração de guias, fechamento de lotes, transmissão, importação de retornos, glosas, recursos, conciliação, relatórios.

---

## 19. Auditoria

Todas as operações críticas gravam `RegistroAuditoria` na mesma transação: criação, edição, fechamento de lote, transmissão, importação, glosas, recursos, conciliação. Cada registro identifica usuário responsável, data/horário (UTC), entidade, ação e origem da operação.

---

## 20. Segurança e privacidade

- Isolamento por clínica e unidade.
- Não armazenar conteúdo clínico desnecessário no módulo financeiro.
- Não colocar laudos, anotações, diagnósticos ou conteúdo sensível em logs.
- Limitar acesso a documentos e arquivos XML.
- Seguir as regras de proteção de dados estabelecidas no projeto e o componente de segurança e privacidade TISS aplicável.
- Proteção contra XXE, DTD, arquivos maliciosos no motor TISS.

---

## 21. Relatórios

Indicadores: produção total, valor faturável, valor em guias abertas/fechadas/enviado/aceito/glosado/recuperado/recebido, saldo pendente, contas vencidas, taxa de glosa, taxa de recuperação, tempo médio de recebimento, produção por profissional/unidade/operadora/especialidade, distribuição por tipo de guia, comparação de competências, evolução mensal.

Relatórios: produção por competência, faturamento por operadora/profissional, guias pendentes/rejeitadas, lotes enviados/aguardando retorno, demonstrativos importados, glosas por motivo, recursos pendentes/vencidos, valores recuperados, recebimentos conciliados, diferenças de conciliação, contas a receber por faixa de vencimento, comparação produção/faturamento/recebimento.

Filtros: período, competência, operadora, plano, unidade, profissional, especialidade, situação, tipo de guia. Exportação CSV/XLSX usando infraestrutura existente. Isolamento por clínica e permissões.

---

## 22. Rotas API

Endpoints organizados (prefixo `/api/faturamento`):
- Dashboard, tabelas de honorários, catálogo TUSS
- Autorizações, guias, itens de guia
- Lotes, fechamento de lotes
- Exportação TISS, importação TISS, validação de XML
- Retornos de operadoras, demonstrativos
- Glosas, recursos
- Conciliação, relatórios
- Histórico e auditoria

Com paginação, filtros, ordenação segura, validação Pydantic, respostas consistentes, códigos HTTP apropriados, tratamento centralizado de erros, transações e idempotency keys para operações críticas.

---

## 23. Componentes frontend

`src/features/faturamento/` com tipos, service, hooks, componentes:
- `DashboardFaturamento.tsx`, `TabelaHonorarios.tsx`, `EditarTabelaHonorarios.tsx`
- `CatalogoTUSS.tsx`, `ImportarCatalogoTUSS.tsx`
- `ListaAutorizacoes.tsx`, `DetalheAutorizacao.tsx`, `NovaAutorizacao.tsx`, `FilaAutorizacoes.tsx`
- `ListaGuias.tsx`, `DetalheGuia.tsx`, `EditarGuia.tsx`, `GerarGuias.tsx`
- `ListaLotes.tsx`, `DetalheLote.tsx`, `CriarLote.tsx`, `ValidarLote.tsx`
- `ExportarTISS.tsx`, `ImportarRetornoTISS.tsx`, `PreviaImportacaoTISS.tsx`
- `Demonstrativos.tsx`, `ListaGlosas.tsx`, `DetalheGlosa.tsx`, `RecursosGlosa.tsx`, `NovoRecurso.tsx`
- `ConciliacaoFaturamento.tsx`, `RelatoriosFaturamento.tsx`, `HistoricoFaturamento.tsx`

Conectados à API real, com paginação, filtros, modais, indicadores, estados de carregamento/vazio, tratamento de erros e feedback de sucesso. Rotas e itens de menu em `App.tsx`. Respeita design system, temas claro/escuro, responsividade.

---

## 24. Migrações

Migrações Alembic em `src/backend/alembic/versions/`, baseadas no head `e55e862ebd14`, com `down_revision` correto, índices, constraints, foreign keys e reversão coerente. Não reescreve migrações anteriores. Teste de upgrade completo desde banco vazio, upgrade da versão atual, downgrade e upgrade novamente.

---

## 25. Testes

Backend: `tests/backend/test_faturamento.py` e arquivos separados por domínio, em PostgreSQL real (pgserver). Cada critério de aceitação vira pelo menos um teste. Frontend: Vitest + Testing Library.

---

## 26. Riscos e limitações

- Transmissão automática para operadoras não é implementada (ausência de API/oficial); uso de arquivos com protocolo manual.
- Catálogo TUSS depende de importação dos arquivos oficiais da ANS; não há lista fictícia embutida.
- Conformidade integral com TISS requer implementação de todas as mensagens do padrão (fora do escopo inicial).
- Valores em Decimal podem exigir adaptação em relatórios que usam centavos inteiros do financeiro existente.

---

## 27. Compatibilidade com versões TISS

O motor TISS é versionado por componente (`tiss/versions.py`). Versões suportadas inicialmente: conteúdo/estrutura 202511, comunicação 04.03.00 e 01.06.00 (conforme configuração por operadora). Uma atualização futura do padrão acrescenta uma nova versão no adaptador, sem reescrever o módulo.

---

## 28. Critérios de aceite

Um usuário autorizado deve conseguir, de ponta a ponta e com persistência em PostgreSQL:

1. Cadastrar ou importar uma tabela de honorários.
2. Consultar códigos TUSS.
3. Gerar uma autorização.
4. Registrar a resposta da operadora.
5. Atender o paciente (consulta `realizada`).
6. Gerar uma guia a partir do atendimento efetivamente realizado.
7. Revisar os dados faturáveis.
8. Agrupar guias em lote.
9. Validar o lote.
10. Gerar XML conforme o padrão TISS implementado.
11. Exportar o arquivo.
12. Registrar o protocolo de transmissão.
13. Importar retorno da operadora.
14. Visualizar itens aprovados e glosados.
15. Criar recursos para glosas.
16. Registrar a decisão.
17. Conciliar recebimentos.
18. Consultar saldos.
19. Visualizar relatórios de produção, faturamento, glosas e recebimentos.

Regras críticas que devem ser testadas:
- Não gerar guia para consulta não realizada.
- Não duplicar guia (idempotência).
- Valores históricos preservados após mudança de tabela.
- Imutabilidade de guias em lotes fechados.
- XML não vulnerável a XXE.
- Importação repetida não duplica lançamentos.
- Isolamento por clínica/unidade.
- Auditoria completa em operações críticas.

---

## 29. Fora do escopo

- Transmissão automática direta para operadoras via API (sem endpoint/credenciais oficiais).
- Conformidade integral com todas as mensagens TISS.
- Segundo sistema de contas a receber, pagamentos ou repasses.
- Duplicação de cadastros de pacientes, convênios, consultas.
- Dados fictícios em produção.
- Alteração do prontuário clínico pelo módulo financeiro.
