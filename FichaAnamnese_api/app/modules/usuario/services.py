"""Regras de negócio de pessoa e usuário."""

from app import services as base
from app.modules.usuario.models import Pessoa, PessoaCreate, Usuario, UsuarioCreate
from app.modules.usuario.schema import PessoaUpdate, UsuarioUpdate
from sqlalchemy.orm import Session


def criar_pessoa(db: Session, dados: PessoaCreate) -> Pessoa:
    """Cadastra a pessoa física, que é o que o usuário aponta."""
    if not dados.nome.strip():
        raise base.invalido("O nome da pessoa não pode ser vazio.")
    return base.salvar(db, Pessoa(**dados.model_dump()))


def obter_pessoa(db: Session, pessoa_id: int) -> Pessoa:
    """Devolve a pessoa ou 404."""
    return base.buscar_ou_404(db, Pessoa, pessoa_id, "Pessoa")


def atualizar_pessoa(db: Session, pessoa_id: int, dados: PessoaUpdate) -> Pessoa:
    """Patch parcial de pessoa."""
    pessoa = obter_pessoa(db, pessoa_id)
    alteracoes = base.patch_ou_422(dados)
    return base.aplicar_alteracoes(db, pessoa, alteracoes)


def criar_usuario(db: Session, dados: UsuarioCreate) -> Usuario:
    """Cria o usuário, checando a pessoa e a unicidade do e-mail.

    O banco já tem UNIQUE em `usuario.email`; a checagem aqui existe para a API
    responder 409 com mensagem legível em vez de deixar vazar um IntegrityError.
    """
    base.exigir_existencia(db, Pessoa, dados.pessoa_id, "Pessoa")
    if _email_em_uso(db, dados.email):
        raise base.conflito(f"O e-mail {dados.email} já está cadastrado.")
    return base.salvar(db, Usuario(**dados.model_dump()))


def obter_usuario(db: Session, usuario_id: int) -> Usuario:
    """Devolve o usuário ou 404."""
    return base.buscar_ou_404(db, Usuario, usuario_id, "Usuário")


def listar_usuarios(
    db: Session,
    email: str | None = None,
    pessoa_id: int | None = None,
    limite: int = 50,
    deslocamento: int = 0,
) -> list[Usuario]:
    """Lista usuários, opcionalmente filtrando por e-mail parcial ou por pessoa."""
    consulta = db.query(Usuario)
    if email:
        consulta = consulta.filter(Usuario.email.ilike(f"%{email}%"))
    if pessoa_id is not None:
        consulta = consulta.filter(Usuario.pessoa_id == pessoa_id)
    return base.paginar(consulta.order_by(Usuario.email), limite, deslocamento)


def atualizar_usuario(db: Session, usuario_id: int, dados: UsuarioUpdate) -> Usuario:
    """Patch parcial de usuário, revalidando e-mail e pessoa se vierem no corpo."""
    usuario = obter_usuario(db, usuario_id)
    alteracoes = base.patch_ou_422(dados)
    if "pessoa_id" in alteracoes:
        base.exigir_existencia(db, Pessoa, alteracoes["pessoa_id"], "Pessoa")
    if "email" in alteracoes and _email_em_uso(db, alteracoes["email"], ignorar=usuario_id):
        raise base.conflito(f"O e-mail {alteracoes['email']} já está cadastrado.")
    return base.aplicar_alteracoes(db, usuario, alteracoes)


def remover_usuario(db: Session, usuario_id: int) -> None:
    """Apaga o usuário. A pessoa continua, pois pode ter fichas respondidas."""
    base.remover(db, obter_usuario(db, usuario_id))


def _email_em_uso(db: Session, email: str, ignorar: int | None = None) -> bool:
    """Diz se o e-mail já existe, podendo ignorar o próprio registro num update."""
    consulta = db.query(Usuario).filter(Usuario.email == email)
    if ignorar is not None:
        consulta = consulta.filter(Usuario.id != ignorar)
    return consulta.first() is not None
