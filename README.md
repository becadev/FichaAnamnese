# FichaAnamnese

Aplicação para criar fichas de Anamnese para estética.

- [Frontend](https://github.com/becadev/FichaAnamnese-Frontend)

## Configuração de ambiente

Nenhum segredo é versionado. Toda credencial vive no `.env` (ignorado pelo git);
o `.env.example` documenta as chaves esperadas, sem valores.

```bash
cd FichaAnamnese_api
cp .env.example .env
chmod 600 .env
```

Gere senhas fortes e **URL-safe** (evita quebrar a `DATABASE_URL`, onde `@` e `#`
são delimitadores):

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(24))"
```

Preencha `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`,
`PGADMIN_DEFAULT_EMAIL`, `PGADMIN_DEFAULT_PASSWORD` e monte a `DATABASE_URL` com
os mesmos valores. Se a senha tiver caracteres especiais, faça URL-encode dela:

```bash
python3 -c "from urllib.parse import quote; print(quote(input(), safe=''))"
```

Confira que tudo foi resolvido antes de subir:

```bash
docker compose config
```

## Como rodar

```bash
cd FichaAnamnese_api
docker compose up -d --build
docker compose ps   # db, api e pgadmin
```

- API: <http://localhost:8000>
- pgAdmin: <http://localhost:5050>
- Postgres: `localhost:5433`

## Rotação de credenciais

As credenciais anteriores foram expostas em commits públicos e estão
**comprometidas**. Ao trocar `POSTGRES_USER`/`POSTGRES_PASSWORD`, o volume
existente ainda guarda a senha antiga — recrie-o:

```bash
docker compose down -v   # apaga o volume postgres_data
docker compose up -d --build
```

> O histórico do git ainda contém os valores antigos. Reescrever o histórico
> (`git filter-repo`) é opcional; o essencial é que as senhas antigas não sejam
> mais válidas em lugar nenhum.

## Testes

```bash
cd FichaAnamnese_api
pip install -r requirements.txt -r requirements-dev.txt
pytest -q
```

O `pytest.ini` cuida de dois detalhes: `pythonpath = .` deixa `app` importável
(sem ele, só `python -m pytest` funciona, não o `pytest` direto), e o
`tests/conftest.py` define uma `DATABASE_URL` de SQLite em memória, porque
`app.database` cria o engine no import e aborta sem ela.

### O que os testes não cobrem (e por quê)

Não há teste que insira registro pelos endpoints. As chaves primárias são
`BigInteger`, que o SQLAlchemy mapeia para `BIGSERIAL` no Postgres — mas no
SQLite não vira o `rowid`, então o insert falha com
`NOT NULL constraint failed`. Em memória ainda há um segundo problema: com o
pool padrão, cada conexão abre um banco novo, e as tabelas criadas pelo
`create_all` não existem para a sessão seguinte.

Para cobrir o caminho com banco, duas saídas (nenhuma adotada ainda):

- subir um Postgres de serviço no job de testes do CI;
- declarar as PKs como `BigInteger().with_variant(Integer, "sqlite")`.

Até lá, os testes cobrem o que roda sem banco: registro das rotas no `main.py` e
as validações de payload, que acontecem antes de qualquer consulta.

## Diagrama de classes UML

O diagrama é gerado a partir do código — não há arquivo de desenho para manter
em dia. Requer o Graphviz:

```bash
sudo apt-get install graphviz
./scripts/diagrama-uml.sh
```

A saída vai para `docs/uml/` (ignorada pelo git):

| Arquivo | Conteúdo | Ferramenta |
| --- | --- | --- |
| `dominio.png` | Diagrama de classes de domínio: entidades, colunas, PK/FK e associações com cardinalidade | `scripts/uml_dominio.py` |
| `dominio.dot` | Fonte Graphviz do diagrama acima | `scripts/uml_dominio.py` |
| `classes_dominio.png` | Diagrama estrutural das classes (inclui os schemas Pydantic e a herança) | `pyreverse` |
| `packages_dominio.png` | Diagrama de pacotes | `pyreverse` |

Opções:

```bash
./scripts/diagrama-uml.sh dominio              # só o diagrama de domínio
./scripts/diagrama-uml.sh codigo               # só o pyreverse
./scripts/diagrama-uml.sh --formato svg        # png (padrão), svg ou pdf
./scripts/diagrama-uml.sh --help
```

O diagrama de domínio sai do registry do SQLAlchemy, e não da leitura estática
do código: os relacionamentos dos modelos são anotados com forward refs em
string (`list["FichaResposta"]`), que o pyreverse não consegue resolver em
associações. Por isso os dois diagramas se complementam.

No CI, o job **Diagrama de classes UML** roda o mesmo script e publica
`docs/uml/` como artefato `diagrama-classes-uml` do build (retido por 30 dias),
disponível para download na página da execução no GitHub Actions.
