"""Regras de negócio do preenchimento de uma ficha pela cliente.

`FichaResposta` é a ficha preenchida; `PerguntaResposta` é cada item dentro
dela; `FichaImagens` são as fotos anexadas ao atendimento.
"""

from app import services as base
from app.models import Status
from app.modules.fichas.models import (
    Ficha,
    FichaImagens,
    FichaPergunta,
    FichaPerguntaOpcao,
    FichaResposta,
    PerguntaResposta,
)
from app.modules.fichas.schema import (
    FichaImagensCreate,
    FichaRespostaCreate,
    ItemPreenchimento,
    PreencherResposta,
)
from app.modules.usuario.models import Pessoa
from sqlalchemy.orm import Session

# `pergunta_resposta.reposta_texto` é VARCHAR(255) no modelo.
TAMANHO_TEXTO = 255


def criar(db: Session, dados: FichaRespostaCreate) -> FichaResposta:
    """Abre uma ficha de resposta para uma pessoa, ainda sem itens."""
    base.exigir_existencia(db, Ficha, dados.ficha_id, "Ficha")
    base.exigir_existencia(db, Pessoa, dados.pessoa_id, "Pessoa")
    base.exigir_existencia(db, Status, dados.status_id, "Status")
    return base.salvar(db, FichaResposta(**dados.model_dump()))


def obter(db: Session, resposta_id: int) -> FichaResposta:
    """Devolve a ficha respondida ou 404."""
    return base.buscar_ou_404(db, FichaResposta, resposta_id, "Ficha de resposta")


def listar(
    db: Session,
    ficha_id: int | None = None,
    pessoa_id: int | None = None,
    status_id: int | None = None,
    limite: int = 50,
    deslocamento: int = 0,
) -> list[FichaResposta]:
    """Lista fichas respondidas, filtrando por ficha, pessoa e/ou status."""
    consulta = db.query(FichaResposta)
    if ficha_id is not None:
        consulta = consulta.filter(FichaResposta.ficha_id == ficha_id)
    if pessoa_id is not None:
        consulta = consulta.filter(FichaResposta.pessoa_id == pessoa_id)
    if status_id is not None:
        consulta = consulta.filter(FichaResposta.status_id == status_id)
    return base.paginar(consulta.order_by(FichaResposta.id.desc()), limite, deslocamento)


def preencher(db: Session, resposta_id: int, dados: PreencherResposta) -> list[PerguntaResposta]:
    """Grava de uma vez todos os itens respondidos.

    Em lote de propósito: metade das respostas gravadas é pior que nenhuma, e um
    único commit no fim deixa o banco desfazer tudo se algum item for recusado.
    """
    resposta = obter(db, resposta_id)
    if not dados.itens:
        raise base.invalido("Envie ao menos uma resposta.")

    perguntas = {pergunta.id: pergunta for pergunta in _perguntas_da_ficha(db, resposta.ficha_id)}
    itens: list[PerguntaResposta] = []
    for item in dados.itens:
        pergunta = perguntas.get(item.pergunta_id)
        if pergunta is None:
            raise base.invalido(f"A pergunta {item.pergunta_id} não é da ficha respondida.")
        itens.append(_montar_item(db, resposta_id, pergunta, item))

    db.add_all(itens)
    db.commit()
    return itens


def anexar_imagem(db: Session, resposta_id: int, dados: FichaImagensCreate) -> FichaImagens:
    """Anexa uma foto do atendimento à ficha respondida."""
    obter(db, resposta_id)
    if dados.ficha_resposta_id != resposta_id:
        raise base.invalido("A imagem precisa apontar para a ficha de resposta da URL.")
    if not dados.arquivo.strip():
        raise base.invalido("O caminho do arquivo não pode ser vazio.")
    return base.salvar(db, FichaImagens(**dados.model_dump()))


def mudar_status(db: Session, resposta_id: int, status_id: int) -> FichaResposta:
    """Move a ficha respondida para outro status (em andamento, concluída...)."""
    resposta = obter(db, resposta_id)
    base.exigir_existencia(db, Status, status_id, "Status")
    if resposta.status_id == status_id:
        raise base.conflito(f"A ficha de resposta {resposta_id} já está nesse status.")
    return base.aplicar_alteracoes(db, resposta, {"status_id": status_id})


def _montar_item(
    db: Session, resposta_id: int, pergunta: FichaPergunta, item: ItemPreenchimento
) -> PerguntaResposta:
    """Valida um item e devolve o registro, ainda sem gravar.

    `pergunta_resposta` tem `resposta_opcao_id` e `reposta_texto` como NOT NULL
    no modelo atual, então toda resposta precisa de uma opção; o texto entra
    como complemento e vira string vazia quando não vem.
    """
    if item.resposta_opcao_id is None:
        raise base.invalido(
            f"Pergunta {pergunta.id}: a opção é obrigatória "
            "(resposta_opcao_id é NOT NULL no modelo atual)."
        )
    opcao = base.buscar_ou_404(db, FichaPerguntaOpcao, item.resposta_opcao_id, "Opção de resposta")
    if opcao.ficha_pergunta_id != pergunta.id:
        raise base.invalido(f"A opção {opcao.id} não pertence à pergunta {pergunta.id}.")

    texto = (item.reposta_texto or "").strip()
    if len(texto) > TAMANHO_TEXTO:
        raise base.invalido(f"Pergunta {pergunta.id}: o texto passa de {TAMANHO_TEXTO} caracteres.")
    return PerguntaResposta(
        ficha_resposta_id=resposta_id,
        resposta_opcao_id=opcao.id,
        reposta_texto=texto,
    )


def _perguntas_da_ficha(db: Session, ficha_id: int) -> list[FichaPergunta]:
    """Todas as perguntas do molde, para validar os itens enviados."""
    return db.query(FichaPergunta).filter(FichaPergunta.ficha_id == ficha_id).all()
