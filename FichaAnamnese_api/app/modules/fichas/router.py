"""Endpoints da ficha (o molde)."""

from datetime import date

from app.dependencies import SessaoDb
from app.modules.fichas import services
from app.modules.fichas.schema import FichaCreate, FichaRead, FichaUpdate
from fastapi import APIRouter, status

router = APIRouter(prefix="/fichas", tags=["fichas"])


@router.post("", response_model=FichaRead, status_code=status.HTTP_201_CREATED)
def criar_ficha(dados: FichaCreate, db: SessaoDb):
    """Cadastra uma ficha."""
    return services.criar(db, dados)


@router.get("", response_model=list[FichaRead])
def listar_fichas(
    db: SessaoDb,
    titulo: str | None = None,
    servico: int | None = None,
    desde: date | None = None,
    ate: date | None = None,
    limite: int = services.LIMITE_PADRAO,
    deslocamento: int = 0,
):
    """Lista fichas, com filtros opcionais de título, serviço e período."""
    return services.listar(db, titulo, servico, desde, ate, limite, deslocamento)


@router.get("/{ficha_id}", response_model=FichaRead)
def detalhar_ficha(ficha_id: int, db: SessaoDb):
    """Devolve uma ficha pelo id."""
    return services.obter(db, ficha_id)


@router.patch("/{ficha_id}", response_model=FichaRead)
def alterar_ficha(ficha_id: int, dados: FichaUpdate, db: SessaoDb):
    """Altera só os campos enviados."""
    return services.atualizar(db, ficha_id, dados)


@router.delete("/{ficha_id}", status_code=status.HTTP_204_NO_CONTENT)
def apagar_ficha(ficha_id: int, db: SessaoDb) -> None:
    """Apaga a ficha, se ela ainda não tiver respostas."""
    services.remover(db, ficha_id)
