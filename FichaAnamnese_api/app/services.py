"""Helpers de persistência compartilhados pelos services dos módulos.

Sem isto, os quatro módulos (fichas, perguntas, respostas e usuário) repetiriam
em cada operação o mesmo "busca, senão 404" e o mesmo "adiciona, commita,
recarrega". Além de ser repetição à toa, o detector de código duplicado do
projeto (`.pylintrc`, com `min-similarity-lines=2`) acusaria os quatro.

Concentrando aqui, cada service fica só com a regra de negócio dele.
"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session


def buscar_ou_404(db: Session, modelo: type, registro_id: int, descricao: str):
    """Devolve o registro ou aborta a requisição com 404."""
    registro = db.get(modelo, registro_id)
    if registro is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{descricao} de id {registro_id} não encontrado.",
        )
    return registro


def exigir_existencia(db: Session, modelo: type, registro_id: int, descricao: str) -> None:
    """Valida uma chave estrangeira antes do insert.

    Serve para devolver 404/422 com mensagem clara em vez de deixar o banco
    estourar um IntegrityError genérico.
    """
    buscar_ou_404(db, modelo, registro_id, descricao)


def conflito(detalhe: str) -> HTTPException:
    """Monta o 409 usado quando uma regra de unicidade é violada."""
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detalhe)


def invalido(detalhe: str) -> HTTPException:
    """Monta o 422 usado quando o payload é coerente mas a regra de negócio não."""
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detalhe)


def patch_ou_422(dados) -> dict:
    """Extrai de um schema de update só os campos realmente enviados.

    Recusa o patch vazio: `PATCH` sem nenhum campo é requisição sem efeito, e
    devolver 200 nela esconde erro de quem chamou. Fica aqui porque os três
    endpoints de update precisavam exatamente disto — e repetir as mesmas três
    linhas nos módulos acusava o detector de código duplicado.
    """
    alteracoes = dados.model_dump(exclude_unset=True)
    if not alteracoes:
        raise invalido("Nenhum campo enviado para alteração.")
    return alteracoes


def salvar(db: Session, registro):
    """Persiste um registro novo e o recarrega com o id gerado pelo banco."""
    db.add(registro)
    db.commit()
    db.refresh(registro)
    return registro


def aplicar_alteracoes(db: Session, registro, alteracoes: dict):
    """Aplica um patch parcial (só os campos enviados) e persiste."""
    for campo, valor in alteracoes.items():
        setattr(registro, campo, valor)
    db.commit()
    db.refresh(registro)
    return registro


def remover(db: Session, registro) -> None:
    """Apaga o registro já carregado."""
    db.delete(registro)
    db.commit()


def paginar(consulta, limite: int, deslocamento: int):
    """Fecha a consulta com offset/limit, na ordem que o SQL exige."""
    return consulta.offset(deslocamento).limit(limite).all()
