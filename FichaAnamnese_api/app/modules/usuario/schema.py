"""Schemas de payload do módulo de usuário.

Os schemas que espelham as tabelas (`PessoaRead`, `UsuarioRead`...) ficam em
`models.py`, junto das entidades. Aqui entram só os corpos de requisição que não
correspondem a uma tabela.
"""

from pydantic import BaseModel, EmailStr


class UsuarioUpdate(BaseModel):
    """Patch parcial de usuário."""

    email: EmailStr | None = None
    pessoa_id: int | None = None


class PessoaUpdate(BaseModel):
    """Patch parcial de pessoa."""

    nome: str | None = None
    sobrenome: int | None = None
