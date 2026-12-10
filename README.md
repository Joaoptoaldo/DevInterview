# DevInterview

Plataforma web para prática de entrevistas técnicas, desenvolvida com Django. Permite que usuários respondam perguntas organizadas por entrevistas e realizem uma autoavaliação baseada em critérios definidos para cada questão.

O projeto foi desenvolvido como exercício prático de aprendizado do Django, aplicando organização em camadas, autenticação, autorização, persistência de dados e testes automatizados.

## Funcionalidades

### Para usuários

- Cadastro de conta e autenticação.
- Catálogo de entrevistas disponíveis.
- Visualização de detalhes, área de conhecimento e dificuldade das entrevistas.
- Início de sessões individuais de prática.
- Registro e edição de respostas durante uma sessão.
- Autoavaliação das respostas com base em critérios predefinidos.
- Conclusão da sessão mediante preenchimento das etapas obrigatórias.
- Visualização dos resultados e histórico de sessões anteriores.

### Para administradores

- Gerenciamento de entrevistas.
- Cadastro e edição de perguntas.
- Cadastro e edição de critérios de avaliação.
- Controle de publicação das entrevistas.
- Acesso administrativo protegido por permissões de usuário.

A aplicação utiliza autoavaliação: o próprio usuário registra se atendeu ou não a cada critério. Não há integração com inteligência artificial ou avaliação automática das respostas.

## Tecnologias

| Tecnologia | Utilização |
|---|---|
| Python 3.13 | Linguagem principal |
| Django 6.0.7 | Framework web |
| SQLite | Banco de dados padrão |
| Bootstrap 5.3.8 | Interface e componentes visuais |
| HTML | Estrutura dos templates |
| python-dotenv | Gerenciamento de variáveis de ambiente |
| dj-database-url | Configuração de conexão com banco de dados |
| Django Test Framework | Testes automatizados |

## Arquitetura e organização

O projeto utiliza uma arquitetura monolítica modular Django, com aplicações organizadas de acordo com suas responsabilidades de negócio.

Documentação técnica complementar está disponível na pasta [docs/](./docs):

- [Arquitetura do projeto](./docs/architecture.md)
- [Guia de desenvolvimento](./docs/development.md)

Cada aplicação concentra seus próprios Models, Views, Forms, URLs, Templates, configurações administrativas e testes. As funcionalidades compartilhadas, como o layout-base, permanecem na pasta global de templates.

```text
DevInterview/
│
├── accounts/
│   ├── migrations/
│   ├── templates/
│   │   └── accounts/
│   │       ├── login.html
│   │       └── register.html
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
│
├── interviews/
│   ├── migrations/
│   ├── templates/
│   │   └── interviews/
│   │       ├── management/
│   │       ├── interview_detail.html
│   │       └── interview_list.html
│   ├── admin.py
│   ├── apps.py
│   ├── decorators.py
│   ├── forms.py
│   ├── models.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
│
├── practice/
│   ├── migrations/
│   ├── templates/
│   │   └── practice/
│   │       ├── assessment_detail.html
│   │       ├── question_detail.html
│   │       ├── session_detail.html
│   │       ├── session_history.html
│   │       └── session_result.html
│   ├── admin.py
│   ├── apps.py
│   ├── forms.py
│   ├── models.py
│   ├── services.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
│
├── templates/
│   └── base.html
│
├── static/
│   └── css/
│       └── site.css
│
├── proj/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

### Responsabilidades das aplicações

- **accounts:** concentra o cadastro de usuários, autenticação e encerramento de sessão, utilizando o sistema de autenticação nativo do Django.
- **interviews:** gerencia o catálogo de entrevistas, perguntas, critérios de avaliação e funcionalidades administrativas relacionadas a esses conteúdos.
- **practice:** gerencia as sessões de prática, respostas, autoavaliações, validações e regras de negócio relacionadas ao andamento e à conclusão das entrevistas.

### Responsabilidades dos principais arquivos

- **models.py:** define as entidades e os relacionamentos de cada aplicação.
- **forms.py:** concentra os formulários, validações e tratamento dos dados recebidos.
- **services.py:** implementa regras de negócio e operações relacionadas à execução e conclusão das sessões de entrevista.
- **views.py:** controla as requisições HTTP e coordena a interação entre Models, Forms e Services.
- **urls.py:** define as rotas de cada aplicação.
- **templates/:** contém as páginas HTML organizadas por aplicação. O layout compartilhado fica em `templates/base.html`.
- **admin.py:** configura a administração dos Models pelo Django Admin.
- **tests.py:** contém os testes automatizados de cada aplicação.
- **migrations/:** armazena o histórico de alterações da estrutura do banco de dados.
- **decorators.py:** concentra os mecanismos de controle de acesso utilizados nas funcionalidades administrativas de entrevistas.

## Modelagem de dados

A aplicação possui seis entidades principais, distribuídas entre as aplicações `interviews` e `practice`.

| Entidade | Aplicação | Responsabilidade |
|---|---|---|
| `Interview` | `interviews` | Representa uma entrevista técnica. |
| `Question` | `interviews` | Armazena as perguntas de uma entrevista. |
| `EvaluationCriterion` | `interviews` | Define os critérios utilizados na autoavaliação de uma pergunta. |
| `InterviewSession` | `practice` | Representa uma tentativa de realização de uma entrevista por um usuário. |
| `Answer` | `practice` | Armazena a resposta fornecida para uma pergunta durante uma sessão. |
| `CriterionAssessment` | `practice` | Registra se um critério foi atendido ou não em determinada resposta. |

As sessões possuem estados de execução, permitindo distinguir sessões em andamento de sessões concluídas.

Restrições de integridade e regras de negócio são aplicadas para proteger os relacionamentos e impedir operações inválidas, como concluir uma sessão com etapas obrigatórias pendentes.

## Fluxo de utilização

1. O usuário acessa o catálogo de entrevistas.
2. Seleciona uma entrevista publicada.
3. Inicia uma nova sessão.
4. Responde às perguntas apresentadas.
5. Avalia cada resposta com base nos critérios disponíveis.
6. Conclui a sessão após preencher todas as etapas obrigatórias.
7. Consulta o resultado e mantém o registro no histórico de sessões.

## Requisitos

- Python 3.13.
- Git.
- pip.

## Instalação e execução

### 1. Clonar o repositório

Clone o repositório utilizando a URL disponibilizada no GitHub e entre na pasta do projeto.

```bash
git clone https://github.com/Joaoptoaldo/DevInterview.git
cd DevInterview
```

### 2. Criar o ambiente virtual

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Instalar as dependências

```bash
pip install -r requirements.txt
```

### 4. Configurar as variáveis de ambiente

Crie um arquivo `.env` na raiz do projeto, utilizando `.env.example` como referência.

**Windows (PowerShell):**

```powershell
Copy-Item .env.example .env
```

Gere uma chave secreta:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Configure o arquivo `.env`:

```env
SECRET_KEY=cole_aqui_a_chave_gerada
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=
```

**Importante:** substitua a chave fictícia presente no arquivo de exemplo por uma chave gerada exclusivamente para o seu ambiente. Não compartilhe nem versione o arquivo `.env`.

### 5. Aplicar as migrações

```bash
python manage.py migrate
```

O projeto utiliza SQLite por padrão, criando o arquivo `db.sqlite3` automaticamente.

### 6. Criar um usuário administrador

```bash
python manage.py createsuperuser
```

Esse usuário poderá acessar o Django Admin e as funcionalidades de gerenciamento restritas a usuários com permissão de staff.

### 7. Executar o servidor

```bash
python manage.py runserver
```

Acesse a aplicação:

- Catálogo: http://127.0.0.1:8000/
- Administração Django: http://127.0.0.1:8000/admin/

Após a instalação, será necessário cadastrar entrevistas, perguntas e critérios para disponibilizar conteúdo no catálogo.

## Testes automatizados

O projeto utiliza o sistema de testes integrado ao Django, com os testes organizados por aplicação.

Para executar todos os testes:

```bash
python manage.py test
```

Para executar os testes de uma aplicação específica:

```bash
python manage.py test accounts
python manage.py test interviews
python manage.py test practice
```

Para verificar a configuração do projeto:

```bash
python manage.py check
```

Para verificar se existem alterações nos Models que ainda não possuem migrations:

```bash
python manage.py makemigrations --check --dry-run
```

A suíte de testes cobre regras de negócio e comportamentos das Views, incluindo:

- Cadastro de usuários e validação dos métodos HTTP.
- Catálogo e gerenciamento de entrevistas.
- Início e conclusão de sessões.
- Salvamento e atualização de respostas.
- Validação dos critérios de autoavaliação.
- Impedimento de operações inválidas.
- Restrição de acesso entre usuários.
- Controle de permissões administrativas.
- Proteção de registros associados ao histórico.
- Consulta dos resultados e histórico de sessões.
