"""Endpoints de pessoa e usuário."""

from app.dependencies import SessaoDb
from app.modules.usuario import services
from app.modules.usuario.models import (
    PessoaCreate,
    PessoaRead,
    UsuarioCreate,
    UsuarioRead,
)
from app.modules.usuario.schema import PessoaUpdate, UsuarioUpdate
from fastapi import APIRouter, status

router = APIRouter(tags=["usuarios"])


@router.post("/pessoas", response_model=PessoaRead, status_code=status.HTTP_201_CREATED)
def criar_pessoa(dados: PessoaCreate, db: SessaoDb):
    """Cadastra a pessoa física."""
    return services.criar_pessoa(db, dados)


@router.get("/pessoas/{pessoa_id}", response_model=PessoaRead)
def detalhar_pessoa(pessoa_id: int, db: SessaoDb):
    """Devolve uma pessoa pelo id."""
    return services.obter_pessoa(db, pessoa_id)


@router.patch("/pessoas/{pessoa_id}", response_model=PessoaRead)
def alterar_pessoa(pessoa_id: int, dados: PessoaUpdate, db: SessaoDb):
    """Altera só os campos enviados."""
    return services.atualizar_pessoa(db, pessoa_id, dados)


@router.post("/usuarios", response_model=UsuarioRead, status_code=status.HTTP_201_CREATED)
def criar_usuario(dados: UsuarioCreate, db: SessaoDb):
    """Cria o usuário de acesso vinculado a uma pessoa."""
    return services.criar_usuario(db, dados)


@router.get("/usuarios", response_model=list[UsuarioRead])
def listar_usuarios(
    db: SessaoDb,
    email: str | None = None,
    pessoa_id: int | None = None,
    limite: int = 50,
    deslocamento: int = 0,
):
    """Lista usuários, filtrando por e-mail parcial ou por pessoa."""
    return services.listar_usuarios(db, email, pessoa_id, limite, deslocamento)


@router.get("/usuarios/{usuario_id}", response_model=UsuarioRead)
def detalhar_usuario(usuario_id: int, db: SessaoDb):
    """Devolve um usuário pelo id."""
    return services.obter_usuario(db, usuario_id)


@router.patch("/usuarios/{usuario_id}", response_model=UsuarioRead)
def alterar_usuario(usuario_id: int, dados: UsuarioUpdate, db: SessaoDb):
    """Altera e-mail e/ou pessoa vinculada."""
    return services.atualizar_usuario(db, usuario_id, dados)


@router.delete("/usuarios/{usuario_id}", status_code=status.HTTP_204_NO_CONTENT)
def apagar_usuario(usuario_id: int, db: SessaoDb) -> None:
    """Apaga o usuário; a pessoa continua cadastrada."""
    services.remover_usuario(db, usuario_id)
