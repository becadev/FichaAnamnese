"""Testes das regras de negócio que não dependem do banco.

Validação de payload acontece antes de qualquer consulta, então estes testes
passam `None` como sessão de propósito: se algum deles tocar o banco, o
`AttributeError` em `None` denuncia que a validação ficou depois do acesso.

O que exige banco (inserir, listar, FK) não é coberto aqui: `BigInteger` como
chave primária não autoincrementa no SQLite, só no Postgres. Ver o README.
"""

from __future__ import annotations

from datetime import date

import pytest
from app.models import Tipo
from app.modules.fichas import services as fichas_services
from app.modules.fichas.models import FichaPergunta
from app.modules.fichas.schema import FichaCreate, FichaUpdate
from app.modules.perguntas import services as perguntas_services
from app.services import patch_ou_422
from fastapi import HTTPException

# Rotas que a API precisa expor. Se um router sair do main.py, cai aqui.
ROTAS_ESPERADAS = {
    ("POST", "/fichas"),
    ("GET", "/fichas/{ficha_id}"),
    ("DELETE", "/fichas/{ficha_id}"),
    ("POST", "/fichas/{ficha_id}/perguntas"),
    ("PUT", "/fichas/{ficha_id}/perguntas/ordem"),
    ("POST", "/perguntas/{pergunta_id}/opcoes"),
    ("POST", "/respostas"),
    ("POST", "/respostas/{resposta_id}/itens"),
    ("POST", "/respostas/{resposta_id}/imagens"),
    ("POST", "/pessoas"),
    ("GET", "/usuarios"),
    ("PATCH", "/usuarios/{usuario_id}"),
}


def _rotas_registradas() -> set[tuple[str, str]]:
    from app.main import app

    registradas = set()
    for rota in app.routes:
        for metodo in getattr(rota, "methods", ()):
            registradas.add((metodo, rota.path))
    return registradas


def test_os_quatro_routers_estao_ligados_no_main() -> None:
    faltando = ROTAS_ESPERADAS - _rotas_registradas()
    assert not faltando, f"rotas não registradas: {sorted(faltando)}"


@pytest.mark.parametrize("titulo", ["", "   ", "\t\n"])
def test_ficha_com_titulo_em_branco_e_recusada(titulo: str) -> None:
    """Título só de espaços passa pelo Pydantic (é `str`), mas não serve."""
    with pytest.raises(HTTPException) as erro:
        fichas_services.criar(None, FichaCreate(servico=1, dt_inclusao="2026-01-01", titulo=titulo))
    assert erro.value.status_code == 422


@pytest.mark.parametrize("limite", [0, -1, fichas_services.LIMITE_MAXIMO + 1])
def test_listagem_recusa_limite_fora_da_faixa(limite: int) -> None:
    with pytest.raises(HTTPException) as erro:
        fichas_services.listar(None, limite=limite)
    assert erro.value.status_code == 422


def test_listagem_recusa_periodo_invertido() -> None:
    with pytest.raises(HTTPException) as erro:
        fichas_services.listar(None, desde=date(2026, 5, 1), ate=date(2026, 1, 1))
    assert "depois do fim" in erro.value.detail


def test_patch_vazio_nao_vira_requisicao_sem_efeito() -> None:
    with pytest.raises(HTTPException) as erro:
        patch_ou_422(FichaUpdate())
    assert erro.value.status_code == 422


def test_patch_devolve_somente_os_campos_enviados() -> None:
    assert patch_ou_422(FichaUpdate(titulo="Facial")) == {"titulo": "Facial"}


@pytest.mark.parametrize(
    ("descricao", "esperado"),
    [
        ("checkbox", True),
        ("Multipla Escolha", True),
        ("  ESCOLHA UNICA  ", True),
        ("texto livre", False),
        ("data", False),
    ],
)
def test_so_pergunta_de_escolha_aceita_opcao(descricao: str, esperado: bool) -> None:
    """A regra compara a descrição normalizada: caixa e espaços não contam."""
    pergunta = FichaPergunta(tipo=Tipo(descricao=descricao))
    assert perguntas_services.aceita_opcao(pergunta) is esperado


def test_pergunta_sem_tipo_carregado_nao_aceita_opcao() -> None:
    assert perguntas_services.aceita_opcao(FichaPergunta()) is False
