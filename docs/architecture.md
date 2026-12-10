# Arquitetura do DevInterview

## Visão geral

O DevInterview é um projeto Django organizado em três aplicações de negócio. `proj` configura o projeto; templates e arquivos estáticos compartilhados ficam nas pastas globais.

```text
accounts/     Cadastro e autenticação
interviews/   Catálogo e gerenciamento do conteúdo das entrevistas
practice/     Sessões, respostas, autoavaliações e conclusão
proj/         Settings e roteamento raiz
templates/    Layout global
static/       CSS e outros recursos compartilhados
```

## Aplicações e entidades

### `accounts`

Usa o modelo de usuário padrão configurado pelo Django; não define modelos de domínio próprios. `RegistrationForm` estende `UserCreationForm` e cadastra username e senha. As rotas usam `LoginView`, `LogoutView` e a view de cadastro da aplicação.

### `interviews`

- `Interview` contém título, slug único, descrição, área, dificuldade, duração e indicador de publicação.
- `Question` pertence a uma entrevista e tem posição, enunciado, tópico e resposta de referência.
- `EvaluationCriterion` pertence a uma pergunta e define um critério posicionado para autoavaliação.

As posições das perguntas são únicas dentro da entrevista (`uniq_question_pos_interview`); as posições dos critérios são únicas dentro da pergunta (`uniq_criterion_pos_question`). O slug da entrevista também é único.

Os formulários validam o slug e as posições duplicadas. A publicação requer ao menos uma pergunta e critérios cadastrados para cada pergunta. A verificação ocorre nos formulários de gerenciamento e no formset usado pelo Django Admin.

### `practice`

- `InterviewSession` representa a tentativa de um usuário para uma entrevista. Tem ID UUID, status (`IN_PROGRESS` ou `COMPLETED`) e horários de início e conclusão.
- `Answer` guarda uma resposta para uma pergunta em uma sessão; há no máximo uma resposta por par sessão/pergunta (`uniq_answer_session_question`).
- `CriterionAssessment` registra o valor booleano `met` para um critério de uma resposta; há no máximo uma avaliação por par resposta/critério (`uniq_assess_answer_criterion`).

## Relacionamentos e integridade

As ações `on_delete` definem o comportamento de exclusão:

- Perguntas e critérios pertencem em cascata à entrevista e à pergunta, respectivamente.
- Uma sessão protege a entrevista referenciada (`PROTECT`); excluir uma entrevista usada por uma sessão é impedido.
- Uma resposta pertence em cascata à sessão, mas protege a pergunta referenciada (`PROTECT`).
- Uma avaliação pertence em cascata à resposta, mas protege o critério referenciado (`PROTECT`).
- A sessão pertence ao usuário em cascata (`CASCADE`); excluir o usuário também exclui suas sessões e os registros dependentes.

Essas regras protegem registros relacionados ao histórico durante exclusões pelo ORM. Não equivalem a imutabilidade geral do banco: as regras de edição após conclusão são aplicadas pelos serviços usados pelo fluxo da aplicação. No Django Admin, sessões, respostas e avaliações são somente para consulta: não permitem adicionar nem excluir registros, e seus campos são somente leitura.

## Autenticação e autorização

O cadastro usa o usuário padrão do Django. As páginas de prática exigem autenticação e as consultas de sessão nas views são limitadas ao usuário autenticado. O histórico também filtra as sessões pelo usuário atual.

As views de gerenciamento em `interviews` usam `staff_required`: usuário não autenticado é redirecionado para login; usuário inativo ou sem `is_staff=True` recebe `PermissionDenied`. O Django Admin usa seu mecanismo padrão de autorização.

## Fluxo de uma sessão

1. A view de início exige login e busca uma entrevista publicada. `start_interview_session` confirma que há perguntas e que cada pergunta tem critérios antes de criar a sessão em uma transação.
2. O usuário salva ou atualiza uma resposta para uma pergunta da entrevista da sessão.
3. Para cada resposta, envia uma avaliação booleana para cada critério da pergunta. A lista de IDs recebida deve corresponder exatamente aos critérios daquela pergunta.
4. A conclusão verifica que a entrevista tem perguntas, que cada pergunta tem critérios, que todas foram respondidas e que as avaliações esperadas existem.
5. Se não houver pendências, o serviço atualiza o status para `COMPLETED` e registra `completed_at`. O resultado calcula a porcentagem de avaliações com `met=True`; o histórico mostra sessões do próprio usuário.

`save_answer`, `save_criterion_assessments` e `complete_interview_session` consultam novamente a sessão dentro de uma transação e usam `select_for_update()` antes de verificar o status. Os dois serviços de gravação e o serviço de conclusão rejeitam operações em sessões concluídas. O bloqueio de linha de `select_for_update()` depende do backend; SQLite não oferece bloqueio efetivo, embora os testes possam verificar a releitura do estado persistido.

As views impedem o acesso a sessões de outros usuários ao buscar por sessão e usuário autenticado. Os serviços também verificam relações entre sessão, entrevista, pergunta, resposta e critérios antes de gravar.

## Responsabilidades por camada

- **Models:** definem entidades, relacionamentos, ações de exclusão e constraints.
- **Forms:** validam os dados recebidos e regras específicas de formulário, como slug, posição e publicação.
- **Views:** coordenam HTTP, autenticação/autorização, formulários, mensagens e chamadas de serviço.
- **Services (`practice/services.py`):** iniciam sessões, salvam respostas e avaliações e validam a conclusão.
- **URLs:** cada aplicação define suas rotas; `proj/urls.py` inclui `accounts`, `interviews` e `practice` na raiz.
- **Templates e estáticos:** páginas específicas ficam em cada aplicação; `templates/base.html` e `static/` são compartilhados.

## URLs

- `accounts.urls`: `/entrar/`, `/sair/` e `/cadastro/`.
- `interviews.urls`: catálogo (`/`), detalhes (`/entrevistas/<slug>/`) e gerenciamento sob `/gerenciar/entrevistas/`.
- `practice.urls`: início de entrevista, detalhes da sessão, perguntas, autoavaliação, conclusão, resultado e `/minhas-entrevistas/`.
- O Django Admin fica em `/admin/`.

O início da sessão e sua conclusão são endpoints POST. O logout também usa POST.

## Migrations e importação de dados legados

### `interviews`

1. `0001_initial` cria `Interview`, `Question`, `EvaluationCriterion` e as constraints de posição.
2. `0002_copy_legacy_data` depende de `0001_initial`. Se nenhuma das três tabelas legadas (`apps_interview`, `apps_question`, `apps_evaluationcriterion`) existir, não importa dados. Se somente parte delas existir, interrompe a migration com erro. Com o conjunto completo, copia os registros preservando os IDs e os relacionamentos.
3. `0003_reset_sequences` depende de `0002_copy_legacy_data` e chama `connection.ops.sequence_reset_sql()` para `Interview`, `Question` e `EvaluationCriterion`, executando os comandos retornados pelo backend. A operação não altera os IDs importados; sua reversão é no-op.

### `practice`

1. `0001_initial` cria `InterviewSession`, `Answer` e `CriterionAssessment`; depende da migration inicial de `interviews` e do modelo de usuário configurado.
2. `0002_copy_legacy_data` depende de `practice.0001_initial` e `interviews.0002_copy_legacy_data`. A cópia ocorre após a importação das entrevistas e perguntas. A migration copia sessões, respostas e avaliações das tabelas `apps_*`, preservando IDs e relacionamentos; trata ausência total ou parcial das tabelas legadas da mesma forma que a migration de `interviews`.
3. `0003_reset_sequences` depende de `0002_copy_legacy_data` e usa a API de reset de sequences para `Answer` e `CriterionAssessment`, que têm chaves auto-incrementáveis. `InterviewSession` usa UUID como chave primária e não é incluída. A reversão é no-op.

As operações de reset usam Models históricos obtidos pelo registry da migration e delegam a geração das instruções ao backend. Um backend pode não gerar instruções de reset; os testes unitários da migration verificam a integração com essa API, não a execução de SQL de PostgreSQL.
