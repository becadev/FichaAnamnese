"""Arquivo TEMPORÁRIO: o antes e o depois do gate de segurança.

Ele começou com dois bugs plantados, para provar que o job
`Bugs de segurança (SAST)` do .github/workflows/ci.yml reprova de verdade e
bloqueia o `Build da imagem` (que tem `needs: [..., seguranca]`):

    B602  subprocess_popen_with_shell_equals_true  CWE-78  (command injection)
    B608  hardcoded_sql_expressions                CWE-89  (SQL injection)

Agora os dois estão corrigidos, e o gate volta a passar. Nenhum `# nosec` foi
usado: a correção eliminou a causa, não silenciou o aviso.

Continua não sendo importado por nenhum módulo da aplicação. Para apagar:

    git rm FichaAnamnese_api/app/_falha_proposital_bandit.py
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.engine.row import Row


def listar_backups(pasta: str) -> list[str]:
    """Antes: `subprocess.run(f"ls -la {pasta}", shell=True)` (B602).

    Com `shell=True`, a string inteira ia para o `/bin/sh -c`, que reinterpreta
    `;`, `|`, `&&` e `$(...)`. Então `pasta = "/tmp; rm -rf ~/dados"` executava
    dois comandos, e `pasta = "$(cat .env)"` expunha as credenciais na saída.

    A correção não é passar lista de argumentos para o `subprocess`: é não
    chamar processo externo nenhum. O `pathlib` lista diretório na própria
    linguagem, então não existe mais comando onde injetar comando — a classe
    inteira de bug desaparece (junto de B404, B603 e B607, que o `import
    subprocess` e a chamada trariam).

    Como bônus, o `pasta` volta a ser só um caminho: um nome com `;` dentro é
    tratado como nome de arquivo, que é o que ele sempre foi.
    """
    raiz = Path(pasta)
    if not raiz.is_dir():
        return []
    return sorted(arquivo.name for arquivo in raiz.iterdir() if arquivo.is_file())


def buscar_ficha_por_nome(conexao: Connection, nome: str) -> list[Row]:
    """Antes: `"... WHERE nome = '" + nome + "'"` (B608).

    O `nome` era colado dentro das aspas da query, então bastava uma aspa
    simples para fechar a string e seguir escrevendo SQL: `x' OR '1'='1`
    devolvia a tabela toda, e um `UNION SELECT` alcançava outras tabelas.

    A correção é parâmetro vinculado. O `:nome` fica no texto da query e o
    valor viaja à parte, no dicionário: o banco compila a instrução primeiro e
    só então encaixa o valor, que para ele é dado e nunca sintaxe. Escapar a
    aspa à mão não serviria — a regra de escape muda com o banco, com o
    encoding e com o contexto (`LIKE`, identificador, `IN (...)`).

    Via ORM isso sai de graça: `session.query(Ficha).filter(Ficha.nome == nome)`
    já gera a consulta parametrizada, e é a forma usada no resto do `app/`.
    """
    consulta = text("SELECT * FROM fichas WHERE nome = :nome")
    return list(conexao.execute(consulta, {"nome": nome}).fetchall())
