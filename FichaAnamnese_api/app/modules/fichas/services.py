"""Regras de negócio da ficha — o molde que a esteticista monta (US2/US12).

A persistência em si (404, commit, paginação) vem de `app.services`; aqui fica
só o que é específico de ficha.
"""

from datetime import date

from app import services as base
from app.modules.fichas.models import Ficha, FichaPergunta, FichaResposta
from app.modules.fichas.schema import FichaCreate, FichaUpdate
from sqlalchemy.orm import Session

LIMITE_PADRAO = 50
LIMITE_MAXIMO = 200


def criar(db: Session, dados: FichaCreate) -> Ficha:
    """Cadastra uma ficha nova."""
    _exigir_titulo(dados.titulo)
    return base.salvar(db, Ficha(**dados.model_dump()))


def obter(db: Session, ficha_id: int) -> Ficha:
    """Devolve a ficha ou 404."""
    return base.buscar_ou_404(db, Ficha, ficha_id, "Ficha")


def listar(
    db: Session,
    titulo: str | None = None,
    servico: int | None = None,
    desde: date | None = None,
    ate: date | None = None,
    limite: int = LIMITE_PADRAO,
    deslocamento: int = 0,
) -> list[Ficha]:
    """Lista fichas com filtros opcionais, da mais recente para a mais antiga.

    Cada filtro só entra na consulta se foi informado — é esse encadeamento de
    `if` que faz esta ser a função de maior complexidade do módulo.
    """
    if limite < 1 or limite > LIMITE_MAXIMO:
        raise base.invalido(f"O limite deve ficar entre 1 e {LIMITE_MAXIMO}.")
    if desde and ate and desde > ate:
        raise base.invalido("O início do período não pode ser depois do fim.")

    consulta = db.query(Ficha)
    if titulo:
        consulta = consulta.filter(Ficha.titulo.ilike(f"%{titulo}%"))
    if servico is not None:
        consulta = consulta.filter(Ficha.servico == servico)
    if desde:
        consulta = consulta.filter(Ficha.dt_inclusao >= desde)
    if ate:
        consulta = consulta.filter(Ficha.dt_inclusao <= ate)

    return base.paginar(consulta.order_by(Ficha.dt_inclusao.desc()), limite, deslocamento)


def atualizar(db: Session, ficha_id: int, dados: FichaUpdate) -> Ficha:
    """Altera só os campos enviados (patch parcial)."""
    ficha = obter(db, ficha_id)
    alteracoes = base.patch_ou_422(dados)
    if "titulo" in alteracoes:
        _exigir_titulo(alteracoes["titulo"])
    return base.aplicar_alteracoes(db, ficha, alteracoes)


def remover(db: Session, ficha_id: int) -> None:
    """Apaga a ficha e as perguntas dela.

    Recusa se alguém já respondeu: apagar levaria as respostas junto, e resposta
    de cliente não se perde por causa de faxina no molde.
    """
    ficha = obter(db, ficha_id)
    respondidas = db.query(FichaResposta).filter(FichaResposta.ficha_id == ficha_id).count()
    if respondidas:
        raise base.conflito(
            f"A ficha {ficha_id} já tem {respondidas} resposta(s) e não pode ser apagada."
        )
    db.query(FichaPergunta).filter(FichaPergunta.ficha_id == ficha_id).delete()
    base.remover(db, ficha)


def _exigir_titulo(titulo: str) -> None:
    """Título em branco passa pelo Pydantic (é `str` válida), mas não serve."""
    if not titulo or not titulo.strip():
        raise base.invalido("O título da ficha não pode ser vazio.")
