# AgroStock — Controle de Estoque e Orçamentos

> App Flask de portfólio para controlo de stock de insumos/alimentos
> agrícolas: dashboard com alerta de stock baixo, CRUD de itens,
> importação/exportação CSV, orçamento e pedido de reposição em .docx
> e API JSON. **Sem autenticação — pensado para uso local** (ver Limitações).

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000.svg)](https://flask.palletsprojects.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

## Funcionalidades

| Funcionalidade | Descrição |
|---|---|
| Dashboard de estoque | Itens e alerta de itens abaixo do estoque mínimo |
| Gestão de itens | Adicionar, editar e excluir (nome, quantidade, tipo de animal, reserva) |
| Orçamento .docx | Empresa, produto, quantidade e valor unitário, com total; a pré-visualização mostra exatamente o conteúdo do documento gerado |
| Pedido de reposição .docx | **Só itens críticos** (quantidade abaixo da reserva/estoque mínimo; padrão 10 quando não definida), com a quantidade a pedir para voltar ao mínimo |
| CSV | Exportação e importação validadas (ver formato abaixo) |
| API JSON | `GET /api/alimentos` |
| Modo escuro | Tema guardado no navegador (`localStorage`) |

## Como correr (clone fresco)

Pré-requisitos: Python 3.10+ e pip. Testado com Python 3.12.

```bash
git clone https://github.com/mannowell/AgroStock.git
cd AgroStock
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Abrir <http://127.0.0.1:5000>. No primeiro arranque a app cria
automaticamente a pasta `instance/`, a base SQLite
`instance/estoque.db` e as tabelas — não é preciso nenhum passo manual
de migração para começar. (Flask-Migrate continua configurado para
evoluções futuras do esquema: `flask --app app db ...`.)

## Configuração (variáveis de ambiente / `.env`)

Copie `.env.example` para `.env` se quiser ajustar algo; tudo é opcional
no uso local e o `.env` é lido no arranque (python-dotenv).

| Variável | Omissão | Notas |
|---|---|---|
| `SECRET_KEY` | gerada e guardada em `instance/.secret_key` | Defina a sua fora do uso local: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | `sqlite:///instance/estoque.db` | Outro SQLite/PostgreSQL (driver não incluído) |
| `HOST` / `PORT` | `127.0.0.1` / `5000` | Sem autenticação, não exponha `HOST=0.0.0.0` a redes não confiáveis |
| `FLASK_DEBUG` | `0` (desligado) | `1` ativa o debugger do Werkzeug — só em desenvolvimento local |

## Formato do CSV de importação

Cabeçalho obrigatório `nome,quantidade,tipo_animal` e coluna opcional
`reserva` (estoque mínimo), em UTF-8, até 2 MB; separador `,` ou `;`
(Excel pt-BR). Linhas inválidas são ignoradas e reportadas com o número
da linha (nome/tipo em falta, quantidade não inteira ou negativa, etc.).
Reimportar atualiza itens com o mesmo nome + tipo de animal em vez de
duplicar. A exportação usa o mesmo formato e neutraliza células que
começariam por `=`, `+`, `-` ou `@` (CSV formula injection).

## Rotas

| Rota | Método | Descrição |
|---|---|---|
| `/` | GET | Dashboard de estoque |
| `/add` | POST | Adicionar item |
| `/edit/<id>` | GET/POST | Editar item |
| `/delete/<id>` | POST | Excluir item |
| `/export` | GET | Exportar CSV |
| `/import` | POST | Importar CSV |
| `/orcamento` | GET/POST | Formulário de orçamento; POST válido gera o .docx |
| `/gerar_orcamento` | POST | Alias do POST de `/orcamento` (compatibilidade) |
| `/generate_document` | GET | Pedido de reposição .docx (só itens críticos) |
| `/api/alimentos` | GET | API JSON com todos os itens |

Todos os formulários POST têm proteção CSRF (Flask-WTF).

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Cobrem arranque com base nova, rotas principais/CRUD, orçamento
(incluindo o conteúdo real do .docx e a exigência de CSRF), reposição
só de críticos e importação CSV válida/inválida.

## Estrutura

```
AgroStock/
├── app.py               # Entrada; host/porta/debug por ambiente
├── app_factory.py       # create_app(): config, CSRF, criação da base
├── config.py            # DATABASE_URL / SECRET_KEY / limite de upload
├── models.py            # Alimento (+ estoque mínimo / crítico / reposição)
├── forms.py             # Formulários WTForms (orçamento e item)
├── routes/rotas.py      # Blueprint principal (rotas + API + CSV + .docx)
├── templates/           # layout, index, edit, orcamento
├── static/css/style.css
├── tests/               # pytest
├── migrations/          # Flask-Migrate/Alembic
├── requirements.txt     # Dependências fixadas
├── requirements-dev.txt # + pytest
├── .env.example
└── LICENSE              # MIT
```

## Limitações (honestas)

- **Sem autenticação nem utilizadores**: qualquer pessoa com acesso ao
  endereço pode ver, alterar, importar e excluir dados, e a API é
  pública. É uma app local/de portfólio; para uso partilhado seria
  preciso adicionar login e servir atrás de HTTPS. Por isso o servidor
  escuta por omissão só em `127.0.0.1`.
- Quantidades são inteiras e sem unidade (kg, sacos, litros).
- Um orçamento tem um único produto/linha.
- SQLite por omissão (adequado a uso local de um utilizador).

## Licença

MIT — ver [LICENSE](LICENSE).

## Autor

**Wellison Oliveira (Mannowell)** — [GitHub](https://github.com/mannowell)
