#!/usr/bin/env bash
# Reproduz localmente os jobs do .github/workflows/ci.yml.
# Uso: ./scripts/ci-local.sh [testes|lint|duplicacao|code-smells|seguranca|diagrama|imagem]
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API="$RAIZ/FichaAnamnese_api"
PY="${PY:-$RAIZ/.venv/bin/python}"
ALVO="${1:-tudo}"
FALHAS=()

executar() {
  local nome="$1"
  shift
  echo ""
  echo "===> $nome"
  if "$@"; then
    echo "OK"
  else
    echo "FALHOU"
    FALHAS+=("$nome")
  fi
}

if [[ "$ALVO" == "tudo" || "$ALVO" == "testes" ]]; then
  executar testes bash -c "cd '$API' && '$PY' -m pytest -q"
fi

if [[ "$ALVO" == "tudo" || "$ALVO" == "lint" ]]; then
  # A ruff-action roda na raiz do repositório, não dentro da API.
  executar lint bash -c "cd '$RAIZ' && '$PY' -m ruff format --check && '$PY' -m ruff check"
fi

if [[ "$ALVO" == "tudo" || "$ALVO" == "duplicacao" ]]; then
  # Arquivos listados um a um: o Pylint não entra em pastas sem __init__.py (ex.: app/modules).
  # --cached --others inclui arquivos novos ainda não commitados.
  executar duplicacao bash -c "cd '$RAIZ' && '$PY' -m pylint \$(git ls-files --cached --others --exclude-standard 'FichaAnamnese_api/app/*.py' 'FichaAnamnese_api/tests/*.py')"
fi

if [[ "$ALVO" == "tudo" || "$ALVO" == "code-smells" ]]; then
  # Mesmo script do job `Code smells` no CI: relatório do radon + gate do xenon.
  executar code-smells bash -c "PY='$PY' '$RAIZ/scripts/code-smells.sh'"
fi

if [[ "$ALVO" == "tudo" || "$ALVO" == "seguranca" ]]; then
  # Mesmo script do job `Bugs de segurança (SAST)` no CI: relatório do bandit e gate.
  executar seguranca bash -c "PY='$PY' '$RAIZ/scripts/seguranca.sh'"
fi

if [[ "$ALVO" == "tudo" || "$ALVO" == "diagrama" ]]; then
  # Mesmo script do job `diagrama` no CI; a saída vai para docs/uml/.
  executar diagrama bash -c "PY='$PY' '$RAIZ/scripts/diagrama-uml.sh'"
fi

# No CI, o job imagem tem `needs: [testes, lint, duplicacao, code-smells, seguranca]`:
# só roda se os cinco passaram. O job diagrama não entra nessa lista, então não
# bloqueia a imagem.
BLOQUEIOS=()
for falha in ${FALHAS[@]+"${FALHAS[@]}"}; do
  case "$falha" in
    testes | lint | duplicacao | code-smells | seguranca) BLOQUEIOS+=("$falha") ;;
  esac
done

if [[ "$ALVO" == "tudo" && ${#BLOQUEIOS[@]} -gt 0 ]]; then
  echo ""
  echo "===> imagem"
  echo "PULADO (depende de: ${BLOQUEIOS[*]})"
elif [[ "$ALVO" == "tudo" || "$ALVO" == "imagem" ]]; then
  executar imagem bash -c "cd '$API' && docker build -t ficha-anamnese-api:local ."
fi

echo ""
if (( ${#FALHAS[@]} )); then
  echo "Jobs com falha: ${FALHAS[*]}"
  exit 1
fi
echo "Todos os jobs passaram."
