from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess  # chamada fixa ao `dot`, sem entrada do usuário
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
API = RAIZ / "FichaAnamnese_api"

# Módulos que definem o domínio. Importá-los é o que registra as classes no
# metadata do SQLAlchemy (mesma lista que o app.main importa antes do create_all).
MODULOS_DOMINIO = (
    "app.models",
    "app.modules.fichas.models",
    "app.modules.usuario.models",
)

COR_CABECALHO = "#d6e4f7"
COR_BORDA = "#2b4a6f"


def carregar_dominio():
    """Importa os modelos e devolve (Base, mappers) já resolvidos."""
    sys.path.insert(0, str(API))
    # app.database exige a variável e monta o engine na importação. Uma URL em
    # memória basta: nada aqui abre conexão, só lê o metadata.
    os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")

    from importlib import import_module

    for modulo in MODULOS_DOMINIO:
        import_module(modulo)

    from app.database import Base
    from sqlalchemy.orm import configure_mappers

    # Resolve as forward refs ("FichaResposta" -> classe) antes de ler os lados.
    configure_mappers()
    return sorted(Base.registry.mappers, key=lambda m: m.class_.__name__)


def escapar(texto: str) -> str:
    """Escapa o que o Graphviz leria como marcação dentro de um label HTML."""
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def descrever_coluna(coluna) -> str:
    """Monta a linha de um atributo: `+ nome: TIPO {PK, FK}`."""
    marcas = []
    if coluna.primary_key:
        marcas.append("PK")
    if coluna.foreign_keys:
        alvos = sorted(fk.target_fullname for fk in coluna.foreign_keys)
        marcas.append("FK &#8594; " + ", ".join(escapar(alvo) for alvo in alvos))
    if not coluna.nullable and not coluna.primary_key:
        marcas.append("NOT NULL")

    linha = f"+ {escapar(coluna.name)}: {escapar(str(coluna.type))}"
    if marcas:
        linha += ' <FONT COLOR="#6b6b6b">{' + ", ".join(marcas) + "}</FONT>"
    return linha


def no_da_classe(mapper) -> str:
    """Emite o nó Graphviz de uma entidade: nome, tabela e atributos."""
    nome = mapper.class_.__name__
    atributos = '<BR ALIGN="LEFT"/>'.join(descrever_coluna(c) for c in mapper.columns)
    if not atributos:
        atributos = "<I>(sem colunas)</I>"

    return (
        f'  "{nome}" [shape=plaintext, label=<\n'
        f'    <TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="6">\n'
        f'      <TR><TD BGCOLOR="{COR_CABECALHO}" ALIGN="CENTER">'
        f"<B>{escapar(nome)}</B><BR/>"
        f'<FONT POINT-SIZE="9" COLOR="#44546a">&#171;tabela&#187; '
        f"{escapar(mapper.local_table.name)}</FONT></TD></TR>\n"
        f'      <TR><TD ALIGN="LEFT" BALIGN="LEFT">{atributos}</TD></TR>\n'
        f"    </TABLE>>];"
    )


def cardinalidade(rel) -> str:
    """Traduz a direção do relacionamento para a multiplicidade UML do alvo."""
    return "*" if rel.uselist else "1"


def coletar_associacoes(mappers) -> list[str]:
    """Emite uma aresta por associação, sem repetir os dois lados do back_populates."""
    vistos: set[frozenset] = set()
    arestas = []

    for mapper in mappers:
        origem = mapper.class_.__name__
        for rel in sorted(mapper.relationships, key=lambda r: r.key):
            destino = rel.mapper.class_.__name__
            inverso = rel.back_populates

            # O par (A.ficha_respostas, B.ficha) descreve uma única associação.
            chave = frozenset({(origem, rel.key), (destino, inverso or "")})
            if chave in vistos:
                continue
            vistos.add(chave)

            # Na notação UML o papel e a multiplicidade ficam na ponta a que se
            # referem: `Ficha.ficha_respostas` descreve o lado FichaResposta.
            ponta_destino = f"{cardinalidade(rel)} {escapar(rel.key)}"
            ponta_origem = "1"
            if inverso is not None:
                rel_inverso = rel.mapper.relationships.get(inverso)
                if rel_inverso is not None:
                    ponta_origem = f"{cardinalidade(rel_inverso)} {escapar(inverso)}"

            arestas.append(
                f'  "{origem}" -> "{destino}" ['
                f"arrowhead=none, "
                f'taillabel="{ponta_origem}", headlabel="{ponta_destino}", '
                f'color="{COR_BORDA}", labelfontsize=9, fontcolor="#44546a", '
                f"labeldistance=2.6, labelangle=14];"
            )

    return arestas


def gerar_dot(mappers) -> str:
    """Monta o fonte Graphviz completo do diagrama."""
    linhas = [
        "digraph dominio {",
        "  graph [rankdir=LR, splines=spline, nodesep=0.9, ranksep=2.2, "
        'fontname="Helvetica", labelloc="t", '
        'label="FichaAnamnese — Diagrama de classes de domínio", fontsize=16];',
        '  node [fontname="Helvetica", fontsize=10];',
        '  edge [fontname="Helvetica"];',
        "",
    ]
    linhas.extend(no_da_classe(m) for m in mappers)
    linhas.append("")
    linhas.extend(coletar_associacoes(mappers))
    linhas.append("}")
    return "\n".join(linhas) + "\n"


def renderizar(origem: Path, formato: str) -> Path | None:
    """Converte o .dot em imagem. Devolve None se o Graphviz não estiver instalado."""
    # O `which` resolve o caminho absoluto. Chamar só "dot" deixaria o PATH do
    # processo escolher o binário (bandit B607); com o caminho resolvido, o que
    # roda é o que o `which` achou.
    dot = shutil.which("dot")
    if dot is None:
        print(
            "AVISO: Graphviz (`dot`) não encontrado — só o .dot foi gerado.\n"
            "       Instale com: sudo apt-get install graphviz",
            file=sys.stderr,
        )
        return None

    destino = origem.with_suffix(f".{formato}")
    # Lista de argumentos (não string) e sem shell=True: nada é reinterpretado
    # por um shell. Os caminhos vêm do próprio script e o `formato` já passou
    # pelo `choices` do argparse.
    subprocess.run(
        [dot, f"-T{formato}", str(origem), "-o", str(destino)],
        check=True,
    )
    return destino


# `--nome` é concatenado num caminho e `--saida` decide a pasta: sem validação,
# os dois escolhem onde o script escreve (`--nome ../../../etc/cron.d/x`). O
# `--formato` não entra nessa conta porque o argparse já o restringe a `choices`.
NOME_SEGURO = re.compile(r"\A[A-Za-z0-9_-]+\Z")


def validar_nome(valor: str) -> str:
    """Aceita `--nome` como nome de arquivo, nunca como caminho."""
    if not NOME_SEGURO.match(valor):
        raise argparse.ArgumentTypeError(
            f"{valor!r} não é nome de arquivo: use letras, números, `_` e `-`"
        )
    return valor


def validar_saida(valor: str) -> Path:
    """Resolve `--saida` e exige que a pasta fique dentro do repositório."""
    pasta = Path(valor).resolve()
    if pasta != RAIZ and RAIZ not in pasta.parents:
        raise argparse.ArgumentTypeError(f"{valor!r} está fora do repositório ({RAIZ})")
    return pasta


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Gera o diagrama de classes UML do domínio (entidades do SQLAlchemy)."
    )
    parser.add_argument(
        "--formato",
        default="png",
        choices=["png", "svg", "pdf", "dot"],
        help="Formato da imagem de saída (padrão: png). `dot` escreve só o fonte.",
    )
    parser.add_argument(
        "--saida",
        type=validar_saida,
        default=str(RAIZ / "docs" / "uml"),
        help="Pasta onde o diagrama é escrito (padrão: docs/uml).",
    )
    parser.add_argument(
        "--nome",
        type=validar_nome,
        default="dominio",
        help="Nome base do arquivo gerado (padrão: dominio).",
    )
    args = parser.parse_args()

    mappers = carregar_dominio()
    if not mappers:
        print("ERRO: nenhuma entidade mapeada encontrada.", file=sys.stderr)
        return 1

    pasta = args.saida
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo_dot = pasta / f"{args.nome}.dot"
    arquivo_dot.write_text(gerar_dot(mappers), encoding="utf-8")

    print(f"{len(mappers)} entidades mapeadas: " + ", ".join(m.class_.__name__ for m in mappers))
    print(f"Fonte Graphviz: {arquivo_dot}")

    if args.formato == "dot":
        return 0

    imagem = renderizar(arquivo_dot, args.formato)
    if imagem is None:
        return 1
    print(f"Imagem: {imagem}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
