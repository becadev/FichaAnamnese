"""Endpoints das perguntas de uma ficha e das opções de resposta."""

from app import services as base
from app.dependencies import SessaoDb
from app.modules.fichas.schema import (
    FichaPerguntaCreate,
    FichaPerguntaOpcaoCreate,
    FichaPerguntaOpcaoRead,
    FichaPerguntaRead,
    ReordenarPerguntas,
)
from app.modules.perguntas import services
from fastapi import APIRouter, status

router = APIRouter(tags=["perguntas"])


@router.post(
    "/fichas/{ficha_id}/perguntas",
    response_model=FichaPerguntaRead,
    status_code=status.HTTP_201_CREATED,
)
def criar_pergunta(ficha_id: int, dados: FichaPerguntaCreate, db: SessaoDb):
    """Acrescenta uma pergunta à ficha."""
    if dados.ficha_id != ficha_id:
        raise base.invalido("A pergunta precisa apontar para a ficha da URL.")
    return services.criar(db, dados)


@router.get("/fichas/{ficha_id}/perguntas", response_model=list[FichaPerguntaRead])
def listar_perguntas(ficha_id: int, db: SessaoDb):
    """Lista as perguntas da ficha na ordem de exibição."""
    return services.listar(db, ficha_id)


@router.put("/fichas/{ficha_id}/perguntas/ordem", response_model=list[FichaPerguntaRead])
def reordenar_perguntas(ficha_id: int, dados: ReordenarPerguntas, db: SessaoDb):
    """Reordena todas as perguntas da ficha de uma vez."""
    return services.reordenar(db, ficha_id, dados)


@router.get("/perguntas/{pergunta_id}", response_model=FichaPerguntaRead)
def detalhar_pergunta(pergunta_id: int, db: SessaoDb):
    """Devolve uma pergunta pelo id."""
    return services.obter(db, pergunta_id)


@router.post(
    "/perguntas/{pergunta_id}/opcoes",
    response_model=FichaPerguntaOpcaoRead,
    status_code=status.HTTP_201_CREATED,
)
def criar_opcao(pergunta_id: int, dados: FichaPerguntaOpcaoCreate, db: SessaoDb):
    """Cadastra uma opção de resposta para a pergunta."""
    return services.adicionar_opcao(db, pergunta_id, dados)


@router.delete("/perguntas/{pergunta_id}", status_code=status.HTTP_204_NO_CONTENT)
def apagar_pergunta(pergunta_id: int, db: SessaoDb) -> None:
    """Apaga a pergunta, se ela ainda não tiver sido respondida."""
    services.remover(db, pergunta_id)
