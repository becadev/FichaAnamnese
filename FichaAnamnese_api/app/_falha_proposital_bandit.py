"""Arquivo TEMPORÁRIO, só para provar que o gate de segurança reprova no CI.

Não é importado por nenhum módulo da aplicação: existe para o job
`Bugs de segurança (SAST)` do .github/workflows/ci.yml encontrar bug de verdade
e falhar — e, com isso, bloquear o job `Build da imagem`, que tem
`needs: [..., seguranca]`.

Os dois bugs plantados, ambos na área de produção (`FichaAnamnese_api/app`),
onde o scripts/seguranca.sh não dispensa regra nenhuma:

    B602  subprocess_popen_with_shell_equals_true  CWE-78  (command injection)
    B608  hardcoded_sql_expressions                CWE-89  (SQL injection)

Esperado: `./scripts/seguranca.sh gate` sai com código 1 apontando as duas.

APAGAR este arquivo depois de conferir o CI vermelho:

    git rm FichaAnamnese_api/app/_falha_proposital_bandit.py
"""

from __future__ import annotations

import subprocess


def listar_backups(pasta: str) -> str:
    """B602: a `pasta` vai para o shell, que reinterpreta `;`, `|` e `$(...)`.

    Com `pasta = "/tmp; rm -rf /"`, o shell executa os dois comandos. A forma
    correta é lista de argumentos e sem `shell=True`.
    """
    comando = f"ls -la {pasta}"
    processo = subprocess.run(comando, shell=True, check=False, capture_output=True, text=True)
    return processo.stdout


def buscar_ficha_por_nome(conexao, nome: str) -> list:
    """B608: o `nome` é concatenado na query, então ele pode fechar a string.

    Com `nome = "x' OR '1'='1"`, a consulta devolve a tabela inteira. A forma
    correta é parâmetro vinculado (`text(...).bindparams()` no SQLAlchemy).
    """
    query = "SELECT * FROM fichas WHERE nome = '" + nome + "'"
    return conexao.execute(query).fetchall()
