"""Regras de negócio das perguntas de uma ficha e das opções de resposta.

Os modelos ficam em `app.modules.fichas.models` (é a mesma agregação no banco);
o que separa este módulo é o conjunto de regras — ordem das perguntas e quais
tipos aceitam opção.
"""

from app import services as base
from app.models import Tipo
from app.modules.fichas.models import (
    Ficha,
    FichaPergunta,
    FichaPerguntaOpcao,
    PerguntaResposta,
)
from app.modules.fichas.schema import (
    FichaPerguntaCreate,
    FichaPerguntaOpcaoCreate,
    ReordenarPerguntas,
)
from sqlalchemy.orm import Session

# `tipo` é tabela de referência preenchida em runtime, então a regra de "este
# tipo precisa de opções" mora aqui, comparando pela descrição normalizada.
TIPOS_COM_OPCAO = frozenset({"multipla escolha", "escolha unica", "checkbox", "sim/nao"})


def criar(db: Session, dados: FichaPerguntaCreate) -> FichaPergunta:
    """Acrescenta uma pergunta à ficha, na posição pedida."""
    base.exigir_existencia(db, Ficha, dados.ficha_id, "Ficha")
    base.exigir_existencia(db, Tipo, dados.tipo_id, "Tipo de pergunta")
    if dados.ordem < 1:
        raise base.invalido("A ordem da pergunta começa em 1.")
    if _ordem_ocupada(db, dados.ficha_id, dados.ordem):
        raise base.conflito(f"A ficha {dados.ficha_id} já tem uma pergunta na ordem {dados.ordem}.")
    return base.salvar(db, FichaPergunta(**dados.model_dump()))


def obter(db: Session, pergunta_id: int) -> FichaPergunta:
    """Devolve a pergunta ou 404."""
    return base.buscar_ou_404(db, FichaPergunta, pergunta_id, "Pergunta")


def listar(db: Session, ficha_id: int) -> list[FichaPergunta]:
    """Lista as perguntas da ficha na ordem de exibição."""
    base.exigir_existencia(db, Ficha, ficha_id, "Ficha")
    return _da_ficha(db, ficha_id)


def reordenar(db: Session, ficha_id: int, dados: ReordenarPerguntas) -> list[FichaPergunta]:
    """Troca a ordem de todas as perguntas da ficha de uma vez.

    Exige o conjunto completo, e não um item só: reordenar de um em um passaria
    por estados onde duas perguntas dividem a mesma posição.
    """
    base.exigir_existencia(db, Ficha, ficha_id, "Ficha")
    perguntas = {pergunta.id: pergunta for pergunta in _da_ficha(db, ficha_id)}
    if len(dados.ordens) != len(perguntas):
        raise base.invalido(
            f"A ficha tem {len(perguntas)} pergunta(s); envie a ordem de todas elas."
        )

    posicoes_usadas: set[int] = set()
    for item in dados.ordens:
        if item.pergunta_id not in perguntas:
            raise base.invalido(f"A pergunta {item.pergunta_id} não é desta ficha.")
        if item.ordem in posicoes_usadas:
            raise base.conflito(f"A ordem {item.ordem} foi enviada mais de uma vez.")
        posicoes_usadas.add(item.ordem)
        perguntas[item.pergunta_id].ordem = item.ordem

    db.commit()
    return _da_ficha(db, ficha_id)


def adicionar_opcao(
    db: Session, pergunta_id: int, dados: FichaPerguntaOpcaoCreate
) -> FichaPerguntaOpcao:
    """Cadastra uma opção de resposta, se o tipo da pergunta admitir opções."""
    pergunta = obter(db, pergunta_id)
    if dados.ficha_pergunta_id != pergunta_id:
        raise base.invalido("A opção precisa apontar para a pergunta da URL.")
    if not aceita_opcao(pergunta):
        descricao = pergunta.tipo.descricao if pergunta.tipo else "desconhecido"
        raise base.invalido(f"Pergunta do tipo '{descricao}' não aceita opções.")
    if not dados.titulo.strip():
        raise base.invalido("O título da opção não pode ser vazio.")
    return base.salvar(db, FichaPerguntaOpcao(**dados.model_dump()))


def remover(db: Session, pergunta_id: int) -> None:
    """Apaga a pergunta e as opções dela, se ninguém a tiver respondido."""
    pergunta = obter(db, pergunta_id)
    respondidas = (
        db.query(PerguntaResposta)
        .join(FichaPerguntaOpcao, PerguntaResposta.resposta_opcao_id == FichaPerguntaOpcao.id)
        .filter(FichaPerguntaOpcao.ficha_pergunta_id == pergunta_id)
        .count()
    )
    if respondidas:
        raise base.conflito(
            f"A pergunta {pergunta_id} já tem {respondidas} resposta(s) e não pode ser apagada."
        )
    db.query(FichaPerguntaOpcao).filter(
        FichaPerguntaOpcao.ficha_pergunta_id == pergunta_id
    ).delete()
    base.remover(db, pergunta)


def aceita_opcao(pergunta: FichaPergunta) -> bool:
    """Diz se o tipo da pergunta é de escolha (e portanto exige opções)."""
    if pergunta.tipo is None:
        return False
    return pergunta.tipo.descricao.strip().lower() in TIPOS_COM_OPCAO


def _da_ficha(db: Session, ficha_id: int) -> list[FichaPergunta]:
    """Perguntas da ficha, já ordenadas pela posição de exibição."""
    return (
        db.query(FichaPergunta)
        .filter(FichaPergunta.ficha_id == ficha_id)
        .order_by(FichaPergunta.ordem)
        .all()
    )


def _ordem_ocupada(db: Session, ficha_id: int, ordem: int) -> bool:
    """Diz se já existe pergunta naquela posição da ficha."""
    return (
        db.query(FichaPergunta)
        .filter(FichaPergunta.ficha_id == ficha_id, FichaPergunta.ordem == ordem)
        .first()
        is not None
    )
