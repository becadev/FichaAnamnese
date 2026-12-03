"""Configuração compartilhada dos testes.

`app.database` cria o engine no momento do import e aborta se `DATABASE_URL`
não estiver no ambiente. Os testes deste pacote não tocam o banco — só precisam
que o import não estoure, então um SQLite em memória serve.
"""

import os

os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
