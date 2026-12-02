#!/usr/bin/env bash
# Gera os diagramas de classes UML do projeto em docs/uml/.
#
#   ./scripts/diagrama-uml.sh [dominio|codigo|tudo] [--formato png|svg|pdf]
#
#   dominio  diagrama de classes de domínio (entidades do SQLAlchemy, com as
#            associações e cardinalidades) — scripts/uml_dominio.py
#   codigo   diagrama estrutural de classes e de pacotes do código, via pyreverse
#   tudo     os dois (padrão)
#
# Requisitos: Graphviz (`dot`) e as dependências de FichaAnamnese_api
# (o pyreverse vem junto do Pylint, em requirements-dev.txt).
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API="$RAIZ/FichaAnamnese_api"
PY="${PY:-$RAIZ/.venv/bin/python}"
SAIDA="$RAIZ/docs/uml"

ALVO="tudo"
FORMATO="png"
while (($#)); do
  case "$1" in
    dominio | codigo | tudo) ALVO="$1" ;;
    --formato) FORMATO="${2:?--formato exige um valor}"; shift ;;
    --formato=*) FORMATO="${1#*=}" ;;
    # Imprime o cabeçalho de comentários deste arquivo, até a primeira linha de código.
    -h | --help)
      awk 'NR>1 && /^#/ {sub(/^# ?/, ""); print; next} NR>1 {exit}' "${BASH_SOURCE[0]}"
      exit 0
      ;;
    *) echo "Argumento desconhecido: $1" >&2; exit 2 ;;
  esac
  shift
done

if ! [[ -x "$PY" ]] && ! command -v "$PY" >/dev/null 2>&1; then
  echo "ERRO: Python não encontrado em '$PY'. Defina PY=/caminho/do/python." >&2
  exit 1
fi

if ! command -v dot >/dev/null 2>&1; then
  echo "ERRO: Graphviz não instalado. Use: sudo apt-get install graphviz" >&2
  exit 1
fi

mkdir -p "$SAIDA"

if [[ "$ALVO" == "tudo" || "$ALVO" == "dominio" ]]; then
  echo "===> Diagrama de classes de domínio"
  "$PY" "$RAIZ/scripts/uml_dominio.py" --formato "$FORMATO" --saida "$SAIDA"
fi

if [[ "$ALVO" == "tudo" || "$ALVO" == "codigo" ]]; then
  echo ""
  echo "===> Diagrama estrutural (pyreverse)"
  # Os módulos vão em caminho pontilhado, não em caminho de arquivo: três deles
  # se chamam `models.py` e, por caminho, o pyreverse trataria como um módulo só.
  # O PYTHONPATH aponta para a API porque os imports do projeto partem de `app`.
  (
    cd "$API"
    PYTHONPATH="$API" DATABASE_URL="${DATABASE_URL:-sqlite+pysqlite:///:memory:}" \
      "$PY" -m pylint.pyreverse.main \
        --output "$FORMATO" \
        --project dominio \
        --output-directory "$SAIDA" \
        --colorized \
        app.models app.modules.fichas.models app.modules.usuario.models
  )
  echo "Imagens: $SAIDA/classes_dominio.$FORMATO e $SAIDA/packages_dominio.$FORMATO"
fi

echo ""
echo "Diagramas em: $SAIDA"
ls -1 "$SAIDA"
