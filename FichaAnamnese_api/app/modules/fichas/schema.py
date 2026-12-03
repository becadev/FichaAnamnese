from datetime import date

# StatusRead/TipoRead moram em app.schemas (e não em app.models, que só tem as
# entidades do SQLAlchemy); PessoaRead mora junto dos modelos de usuário.
from app.modules.usuario.models import PessoaRead
from app.schemas import StatusRead, TipoRead
from pydantic import BaseModel


class FichaBase(BaseModel):
    servico: int
    dt_inclusao: date
    titulo: str


class FichaCreate(FichaBase):
    pass


class FichaRead(FichaBase):
    id: int
    model_config = {"from_attributes": True}


# --- FichaPergunta ---
class FichaPerguntaBase(BaseModel):
    titulo: str
    tipo_id: int
    ficha_id: int
    ordem: int


class FichaPerguntaCreate(FichaPerguntaBase):
    pass


class FichaPerguntaRead(FichaPerguntaBase):
    id: int
    tipo: TipoRead
    model_config = {"from_attributes": True}


# --- FichaPerguntaOpcao ---
class FichaPerguntaOpcaoBase(BaseModel):
    titulo: str
    ficha_pergunta_id: int


class FichaPerguntaOpcaoCreate(FichaPerguntaOpcaoBase):
    pass


class FichaPerguntaOpcaoRead(FichaPerguntaOpcaoBase):
    id: int
    model_config = {"from_attributes": True}


# --- FichaResposta ---
class FichaRespostaBase(BaseModel):
    ficha_id: int
    pessoa_id: int
    status_id: int


class FichaRespostaCreate(FichaRespostaBase):
    pass


class FichaRespostaRead(FichaRespostaBase):
    id: int
    status: StatusRead
    pessoa: PessoaRead
    model_config = {"from_attributes": True}


# --- PerguntaResposta ---
class PerguntaRespostaBase(BaseModel):
    reposta_texto: str  # mantido como no DDL original
    resposta_opcao_id: int
    ficha_resposta_id: int


class PerguntaRespostaCreate(PerguntaRespostaBase):
    pass


class PerguntaRespostaRead(PerguntaRespostaBase):
    id: int
    resposta_opcao: FichaPerguntaOpcaoRead
    model_config = {"from_attributes": True}


# --- FichaImagens ---
class FichaImagensBase(BaseModel):
    arquivo: str
    descricao: str
    ficha_resposta_id: int


class FichaImagensCreate(FichaImagensBase):
    pass


class FichaImagensRead(FichaImagensBase):
    id: int
    model_config = {"from_attributes": True}


# --- Payloads de operação (não espelham tabela) ---
class FichaUpdate(BaseModel):
    """Patch parcial de ficha: só os campos enviados são alterados."""

    servico: int | None = None
    dt_inclusao: date | None = None
    titulo: str | None = None


class OrdemPergunta(BaseModel):
    """Uma posição nova para uma pergunta, usada na reordenação em lote."""

    pergunta_id: int
    ordem: int


class ReordenarPerguntas(BaseModel):
    """Corpo do PUT que reordena todas as perguntas de uma ficha."""

    ordens: list[OrdemPergunta]


class ItemPreenchimento(BaseModel):
    """Resposta a uma pergunta: texto livre ou opção escolhida, nunca os dois."""

    pergunta_id: int
    reposta_texto: str | None = None
    resposta_opcao_id: int | None = None


class PreencherResposta(BaseModel):
    """Corpo do POST que preenche uma ficha de resposta de uma vez."""

    itens: list[ItemPreenchimento]
