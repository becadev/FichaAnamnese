"""Endpoints da ficha preenchida pela cliente."""

from app.dependencies import SessaoDb
from app.modules.fichas.schema import (
    FichaImagensCreate,
    FichaImagensRead,
    FichaRespostaCreate,
    FichaRespostaRead,
    PerguntaRespostaRead,
    PreencherResposta,
)
from app.modules.respostas import services
from fastapi import APIRouter, status

router = APIRouter(prefix="/respostas", tags=["respostas"])


@router.post("", response_model=FichaRespostaRead, status_code=status.HTTP_201_CREATED)
def abrir_resposta(dados: FichaRespostaCreate, db: SessaoDb):
    """Abre uma ficha de resposta para uma pessoa, ainda sem itens."""
    return services.criar(db, dados)


@router.get("", response_model=list[FichaRespostaRead])
def listar_respostas(
    db: SessaoDb,
    ficha_id: int | None = None,
    pessoa_id: int | None = None,
    status_id: int | None = None,
    limite: int = 50,
    deslocamento: int = 0,
):
    """Lista fichas respondidas, com filtros opcionais."""
    return services.listar(db, ficha_id, pessoa_id, status_id, limite, deslocamento)


@router.get("/{resposta_id}", response_model=FichaRespostaRead)
def detalhar_resposta(resposta_id: int, db: SessaoDb):
    """Devolve uma ficha respondida pelo id."""
    return services.obter(db, resposta_id)


@router.post(
    "/{resposta_id}/itens",
    response_model=list[PerguntaRespostaRead],
    status_code=status.HTTP_201_CREATED,
)
def preencher_resposta(resposta_id: int, dados: PreencherResposta, db: SessaoDb):
    """Grava de uma vez todos os itens respondidos."""
    return services.preencher(db, resposta_id, dados)


@router.post(
    "/{resposta_id}/imagens",
    response_model=FichaImagensRead,
    status_code=status.HTTP_201_CREATED,
)
def anexar_imagem(resposta_id: int, dados: FichaImagensCreate, db: SessaoDb):
    """Anexa uma foto do atendimento."""
    return services.anexar_imagem(db, resposta_id, dados)


@router.patch("/{resposta_id}/status/{status_id}", response_model=FichaRespostaRead)
def mudar_status(resposta_id: int, status_id: int, db: SessaoDb):
    """Move a ficha respondida para outro status."""
    return services.mudar_status(db, resposta_id, status_id)
