from fastapi import FastAPI

# Todo módulo de modelo precisa ser importado antes do create_all: é o import que
# registra a classe no metadata. app.models traz Status e Tipo, que antes só
# chegavam de carona nos imports cruzados entre os módulos.
from app import models  # noqa: F401
from app.database import Base, engine
from app.modules.fichas import models as fichas_models  # noqa: F401
from app.modules.fichas import router as fichas_router
from app.modules.perguntas import router as perguntas_router
from app.modules.respostas import router as respostas_router
from app.modules.usuario import models as usuario_models  # noqa: F401
from app.modules.usuario import router as usuario_router

app = FastAPI(title="FichaAnamnese API")

Base.metadata.create_all(bind=engine)

# Um router por módulo de regra de negócio. A ordem só afeta o agrupamento
# mostrado no /docs.
app.include_router(fichas_router.router)
app.include_router(perguntas_router.router)
app.include_router(respostas_router.router)
app.include_router(usuario_router.router)


@app.get("/")
def raiz():
    return {"mensagem": "API rodando!"}
