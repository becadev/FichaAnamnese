"""Dependências injetadas nos routers via `Depends`."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import SessionLocal


def get_db() -> Iterator[Session]:
    """Abre uma sessão por requisição e fecha no fim, inclusive se der erro.

    O `yield` (e não `return`) é o que faz o FastAPI tratar isto como
    dependência de ciclo de vida: o `finally` roda depois da resposta.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Alias usado na assinatura dos endpoints: `db: SessaoDb`.
# Em `Annotated`, e não como valor padrão (`db: Session = Depends(get_db)`),
# porque chamada de função em argumento padrão é o B008 do bugbear, que o Ruff
# tem ligado neste projeto (ver ruff.toml).
SessaoDb = Annotated[Session, Depends(get_db)]
