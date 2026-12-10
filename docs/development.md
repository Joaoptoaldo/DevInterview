# Guia de desenvolvimento

## Pré-requisitos

- Python 3.13, versão indicada pelo projeto. O repositório não fixa uma versão de interpretador.
- pip e Git.
- Pacotes e versões fixados em `requirements.txt`:
  `Django==6.0.7`, `dj-database-url==3.1.2`, `python-dotenv==1.2.2`,
  `asgiref==3.12.1`, `sqlparse==0.5.5` e `tzdata==2026.3`.

## Instalação local

No PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

O projeto carrega `.env` com `python-dotenv`. O `.env.example` contém valores de exemplo: substitua a chave `SECRET_KEY` por uma chave gerada para o seu ambiente e mantenha `.env` fora do controle de versão. O exemplo configura `DEBUG=True` e hosts locais para desenvolvimento.

### Variáveis de ambiente

| Variável | Comportamento |
|---|---|
| `SECRET_KEY` | Obrigatória; a inicialização falha se estiver ausente. |
| `DEBUG` | Booleano; padrão `False`. |
| `ALLOWED_HOSTS` | Lista separada por vírgulas; padrão vazio. |
| `DATABASE_URL` | Opcional. Se não estiver definida ou estiver vazia, usa SQLite em `db.sqlite3`; se preenchida, `dj-database-url` configura a conexão. |
| `SECURE_SSL_REDIRECT` | Booleano; padrão `False`. Redireciona HTTP para HTTPS quando ativado. |
| `SESSION_COOKIE_SECURE` | Booleano; padrão `False`. Restringe o cookie de sessão a HTTPS quando ativado. |
| `CSRF_COOKIE_SECURE` | Booleano; padrão `False`. Restringe o cookie CSRF a HTTPS quando ativado. |
| `SECURE_HSTS_SECONDS` | Inteiro; padrão `0` (HSTS desativado). |
| `TRUST_X_FORWARDED_PROTO` | Booleano; padrão `False`. Quando ativado, confia em `X-Forwarded-Proto` conforme `SECURE_PROXY_SSL_HEADER`. Use somente atrás de um proxy confiável que sobrescreva esse cabeçalho. |

As opções booleanas aceitam `1`, `true`, `yes` ou `on` (sem distinção entre maiúsculas e minúsculas). O projeto não lê `CSRF_TRUSTED_ORIGINS` de uma variável de ambiente própria.

Em desenvolvimento, mantenha HTTP e as proteções HTTPS desativadas. Em produção, configure uma `SECRET_KEY` própria, `DEBUG=False`, os hosts reais e as proteções adequadas ao deployment. Ative HSTS somente depois de confirmar que o domínio usa HTTPS. `check --deploy` ajuda a identificar configurações de produção ainda ausentes; seus avisos não são substituídos por esta documentação.

### Banco de dados

SQLite é o banco padrão e não exige configuração adicional. `DATABASE_URL` permite fornecer outra URL de banco, que é interpretada por `dj-database-url`. Embora essa configuração possa descrever uma conexão PostgreSQL, `requirements.txt` não inclui um driver PostgreSQL; portanto, é necessário disponibilizar um driver compatível separadamente antes de conectar a esse backend. Não há validação de PostgreSQL incluída neste projeto.

## Migrations e banco local

Após configurar o ambiente:

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

`makemigrations` compara os Models com o estado das migrations e cria arquivos de migration; ele não aplica essas alterações ao banco. `migrate` aplica as migrations pendentes ao banco configurado. Para inspecionar se há alterações de Models sem migration, sem criar arquivos:

```powershell
python manage.py makemigrations --check --dry-run
```

As migrations `0002_copy_legacy_data` importam dados das tabelas legadas `apps_*` quando o conjunto esperado de tabelas existe. As migrations `0003_reset_sequences` usam a API do Django para redefinir sequences após a importação de IDs explícitos nos Models com chave primária auto-incrementável. Consulte [architecture.md](./architecture.md) para detalhes e dependências.

## Arquivos estáticos e mídia

`STATICFILES_DIRS` aponta para `static/` durante o desenvolvimento e `STATIC_ROOT` aponta para `staticfiles/`, destino da coleta para publicação. Antes de preparar arquivos estáticos para produção:

```powershell
python manage.py collectstatic --noinput
```

O servidor da plataforma de publicação deve servir `staticfiles/` sob `STATIC_URL`. As rotas locais de arquivos estáticos e mídia em `proj/urls.py` só são adicionadas quando `DEBUG=True`. O projeto configura `MEDIA_ROOT` e `MEDIA_URL`, mas não implementa fluxo de upload nem armazenamento de mídia.

## Rotas principais

- `/`: catálogo de entrevistas.
- `/entrar/`, `/sair/` e `/cadastro/`: autenticação e cadastro; o logout é feito por POST.
- `/entrevistas/<slug>/`: detalhes de uma entrevista.
- `/entrevistas/<slug>/iniciar/`: início de sessão por POST.
- `/sessoes/<uuid>/`: sessão; rotas filhas atendem perguntas, autoavaliação, conclusão e resultado.
- `/minhas-entrevistas/`: histórico do usuário autenticado.
- `/gerenciar/entrevistas/`: gerenciamento restrito a usuários ativos com `is_staff=True`.
- `/admin/`: Django Admin.

## Verificações e testes

```powershell
python manage.py check
python manage.py check --deploy
python manage.py makemigrations --check --dry-run
python manage.py test
```

Para executar os testes de uma aplicação:

```powershell
python manage.py test accounts
python manage.py test interviews
python manage.py test practice
```

## Organização do código

- Regras de execução e conclusão das sessões ficam em `practice/services.py`.
- Validações relacionadas a formulários ficam nos formulários correspondentes.
- Views coordenam requisições HTTP, autorização, formulários e serviços.
- Templates específicos ficam junto das aplicações; `templates/base.html` e `static/` são compartilhados.
