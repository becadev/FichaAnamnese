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

## Code smells

A detecção é por **métricas**, calculadas a partir do código — não há lista de
smells para manter à mão. Duas ferramentas, instaladas por
`requirements-dev.txt`:

| Ferramenta | Papel |
| --- | --- |
| `radon` | calcula as métricas e imprime o relatório |
| `xenon` | converte as notas do `radon` em código de saída, para o CI reprovar |

Duas métricas:

- **Complexidade ciclomática (CC)**, por função/método/classe — quantos caminhos
  de execução o bloco tem. CC alta é o smell de *método longo / cheio de `if`*.
- **Índice de manutenibilidade (MI)**, por arquivo — métrica composta (volume de
  Halstead, CC, linhas e comentários). MI baixo é o smell de *arquivo difícil de
  mexer*.

Escalas de nota do `radon` (A é o melhor):

| Métrica | A | B | C | D | E | F |
| --- | --- | --- | --- | --- | --- | --- |
| CC (por bloco) | 1-5 | 6-10 | 11-20 | 21-30 | 31-40 | 41+ |
| MI (por arquivo) | 100-20 | 19-10 | 9-0 | — | — | — |

Rodando:

```bash
./scripts/code-smells.sh              # relatório e depois o gate (padrão)
./scripts/code-smells.sh relatorio    # só as métricas, sem reprovar
./scripts/code-smells.sh gate         # só os limiares
./scripts/code-smells.sh --help
```

O gate analisa `FichaAnamnese_api/app` e `FichaAnamnese_api/tests`, e reprova
quando algum destes limiares é estourado:

| Variável | Padrão | Significado |
| --- | --- | --- |
| `CC_BLOCO` | `B` | nenhum bloco acima da nota B (CC > 10 reprova) |
| `CC_MODULO` | `A` | média de CC de cada arquivo tem que ficar em A |
| `CC_MEDIA` | `A` | média de CC do projeto inteiro tem que ficar em A |
| `MI_MINIMO` | `B` | nenhum arquivo em B ou pior (MI < 20 reprova) |

Os limiares são variáveis de ambiente, úteis para apertar o critério sem mexer
no script:

```bash
CC_BLOCO=A ./scripts/code-smells.sh gate
```

No CI, o job **Code smells** roda o mesmo script. Ele bloqueia o job
**Build da imagem** (junto de *Testes*, *Lint* e *Código duplicado*): a imagem só
é construída se o gate passar.

## Bugs de segurança (SAST)

A análise estática de segurança é feita pelo [`bandit`](https://bandit.readthedocs.io),
instalado por `requirements-dev.txt`. Ele percorre a AST de cada arquivo `.py` e
aplica regras com id próprio (`B1xx`-`B7xx`), cada uma ligada a uma
[CWE](https://cwe.mitre.org) — ou seja, encontra o bug no código, antes de
qualquer execução.

Exemplos do que ele pega e o Ruff não procura:

| Regra | Bug | CWE |
| --- | --- | --- |
| `B602` | `subprocess` com `shell=True` | CWE-78 (command injection) |
| `B608` | SQL montado por concatenação de string | CWE-89 (SQL injection) |
| `B105`-`B107` | senha ou token embutido no código | CWE-259 |
| `B501` | requisição TLS com `verify=False` | CWE-295 |
| `B324` | hash fraco (MD5, SHA-1) para senha | CWE-327 |
| `B506` | `yaml.load` sem `SafeLoader` | CWE-20 |
| `B307` | `eval` em entrada | CWE-78 |

Cada ferramenta do CI cobre uma classe de problema diferente:

| Ferramenta | O que procura |
| --- | --- |
| `ruff check` (famílias `F` e `B`) | bugs prováveis, imports e variáveis mortos |
| `bandit` | **bugs de segurança** |
| `radon`/`xenon` | code smells por métricas |
| `pylint` | código duplicado |

Rodando:

```bash
./scripts/seguranca.sh              # relatório e depois o gate (padrão)
./scripts/seguranca.sh relatorio    # só os achados, sem reprovar
./scripts/seguranca.sh gate         # só o gate
./scripts/seguranca.sh --help
```

### Duas áreas, dois critérios

O gate roda em duas passadas, porque o risco não é o mesmo nos dois lugares:

- **produção** (`FichaAnamnese_api/app`) — nenhum achado é aceito e nenhuma
  regra é desligada. É o código que vai para a imagem Docker e atende
  requisição. Hoje está limpo.
- **auxiliar** (`FichaAnamnese_api/tests` e `scripts`) — igual, menos as regras
  de `SKIPS_AUXILIAR`, que aqui só apontariam o jeito certo de chamar programa
  externo:

| Regra | Por que é dispensada na área auxiliar |
| --- | --- |
| `B101` `assert_used` | `assert` é a API do pytest. O aviso existe porque `python -O` descarta asserts, e teste nunca roda otimizado |
| `B404` `import subprocess` | avisa do import em si, não de um uso perigoso |
| `B603` `subprocess_without_shell_equals_true` | dispara em toda chamada feita com lista de argumentos — que é justamente a forma segura. A regra que importa, a `B602` (`shell=True`), fica ligada |
| `B607` `start_process_with_partial_path` | `git` e `docker` chamados pelo nome nos testes |

Filtros e dispensas são variáveis de ambiente, úteis para apertar o critério sem
mexer no script:

| Variável | Padrão | Significado |
| --- | --- | --- |
| `SEVERIDADE` | `low` | reprova a partir desta severidade (`all`/`low`/`medium`/`high`) |
| `CONFIANCA` | `low` | reprova a partir desta confiança |
| `SKIPS_AUXILIAR` | `B101,B404,B603,B607` | regras dispensadas na área auxiliar |

```bash
SKIPS_AUXILIAR=B101 ./scripts/seguranca.sh gate   # só o assert do pytest dispensado
```

Uma exceção pontual se marca no próprio código, com `# nosec BXXX` e o motivo ao
lado — assim a dispensa aparece na revisão, em vez de sumir numa regra desligada
para o projeto todo.

No CI, o job **Bugs de segurança (SAST)** roda o mesmo script e bloqueia o job
**Build da imagem** (junto de *Testes*, *Lint*, *Código duplicado* e *Code
smells*): a imagem só é construída se o gate passar.

### Limitações conhecidas

- **Nomes em português.** As regras `B105`-`B107` (senha embutida) decidem pelo
  nome da variável, e a lista de palavras é fixa e em inglês (`password`,
  `pass`, `pwd`, `secret`, `token`) — não é configurável. `SENHA = "..."` passa
  batido. O que cobre esse risco aqui é o `tests/test_secrets_hygiene.py`, que
  varre os arquivos versionados procurando credencial literal.
- **Vulnerabilidade em dependência não é bug no código.** O `bandit` analisa o
  código deste repositório, não os pacotes instalados. Para as dependências há o
  `pip-audit` (em `requirements.txt`), que consulta bases de CVE:

  ```bash
  cd FichaAnamnese_api
  pip-audit -r requirements.txt -r requirements-dev.txt
  ```

  Ele **não** está no CI: hoje acusa vulnerabilidade em dependência transitiva
  (`starlette`, `ecdsa`, `dnspython`), e ligar o gate antes de atualizar as
  versões deixaria o pipeline vermelho por motivo alheio ao código.

## Qualidade do código (SonarCloud)

Os gates do CI (`ruff`, `pylint`, `radon`/`xenon`) respondem passa ou não passa
no commit atual. O [SonarCloud](https://sonarcloud.io) é o serviço externo que
guarda o histórico: ele reanalisa o repositório e mostra bugs, vulnerabilidades,
code smells, duplicação e *security hotspots* em um painel, com um *quality
gate* focado no **código novo** — o que mudou desde a última análise.

Painel do projeto:
<https://sonarcloud.io/project/overview?id=becadev_FichaAnamnese>

A análise usada é a **Automatic Analysis**: o SonarCloud lê o repositório direto
do GitHub a cada push, então **não há nada no `ci.yml` nem arquivo de
configuração a manter aqui**. A vinculação é feita uma vez pelo painel:

1. Entrar no SonarCloud com a conta do GitHub e instalar o app
   **SonarQubeCloud**, liberando o acesso a este repositório.
2. Importar a organização `becadev` e escolher o plano **Free**.
3. Menu **✚** > **Analyze new project** > selecionar `FichaAnamnese` >
   **Set up** > definir o código novo > **Create project**.
4. Deixar a *Automatic Analysis* ligada — é o padrão de quem importa um
   repositório.

Visibilidade: projetos novos nascem privados. Como o repositório é público,
deixe o projeto público também — no plano Free, análise de projeto público é
ilimitada e a de projeto privado é limitada a 50k linhas.

### O que a análise automática não cobre

- **Cobertura de teste.** Ela não lê relatório de cobertura; o painel fica sem
  essa métrica. Para tê-la seria preciso um job no `ci.yml` rodando
  `pytest --cov` e a action `SonarSource/sonarqube-scan-action`, com o token do
  Sonar em um secret `SONAR_TOKEN` — e, nesse caso, a *Automatic Analysis* tem
  que ser desligada, porque o Sonar não aceita as duas formas ao mesmo tempo.
- **Toda branch.** No plano Free, a análise fica na branch principal e nos PRs
  com destino nela. Branch de feature sem PR não é analisada.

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
