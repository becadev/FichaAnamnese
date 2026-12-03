#!/usr/bin/env bash
# Detecta code smells por métricas de complexidade do código.
#
#   ./scripts/code-smells.sh [relatorio|gate|tudo]
#
#   relatorio  imprime as métricas de todos os blocos e arquivos (não falha)
#   gate       aplica os limiares e falha se algum for estourado
#   tudo       relatório e depois o gate (padrão)
#
# Duas métricas, duas ferramentas:
#
#   Complexidade ciclomática (CC), por função/método/classe — `radon cc` mostra,
#   `xenon` reprova. Mede quantos caminhos de execução o bloco tem; alta CC é o
#   smell de "método longo / cheio de if".
#
#   Índice de manutenibilidade (MI), por arquivo — `radon mi`. Métrica composta
#   (volume de Halstead + CC + linhas + comentários); MI baixo é o smell de
#   "arquivo difícil de mexer".
#
# Escalas de nota do radon (A é o melhor):
#
#   CC por bloco:    A = 1-5   B = 6-10   C = 11-20   D = 21-30   E = 31-40   F = 41+
#   MI por arquivo:  A = 100-20          B = 19-10               C = 9-0
#
# Limiares aplicados pelo gate (ajustáveis por variável de ambiente):
#
#   CC_BLOCO=B     nenhum bloco pode passar da nota B (CC > 10 reprova)
#   CC_MODULO=A    média de CC de cada arquivo precisa ficar na nota A
#   CC_MEDIA=A     média de CC do projeto inteiro precisa ficar na nota A
#   MI_MINIMO=B    nenhum arquivo pode cair para B ou pior (MI < 20 reprova)
#
# Requisitos: radon e xenon, de FichaAnamnese_api/requirements-dev.txt.
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${PY:-$RAIZ/.venv/bin/python}"

# O radon entra nas subpastas sozinho, então basta apontar os dois diretórios
# (ao contrário do Pylint da duplicação, que precisa dos arquivos um a um).
ALVOS=("FichaAnamnese_api/app" "FichaAnamnese_api/tests")

CC_BLOCO="${CC_BLOCO:-B}"
CC_MODULO="${CC_MODULO:-A}"
CC_MEDIA="${CC_MEDIA:-A}"
MI_MINIMO="${MI_MINIMO:-B}"

# Nem o radon nem o xenon reclamam de uma nota inválida: eles devolvem lista
# vazia e código 0, ou seja, um limiar errado faria o gate passar em silêncio.
# E o `radon mi --min` ainda é sensível à caixa (`b` não filtra nada, `B` sim).
# Por isso a validação e o `^^` (maiúsculas) ficam aqui, antes de qualquer chamada.
validar_nota() {
  local nome="$1" valor="${2^^}" permitidas="$3"
  if [[ ! " $permitidas " == *" $valor "* ]]; then
    echo "ERRO: $nome='$2' inválido. Use uma destas notas: $permitidas" >&2
    exit 2
  fi
  printf '%s' "$valor"
}

ALVO="tudo"
while (($#)); do
  case "$1" in
    relatorio | gate | tudo) ALVO="$1" ;;
    # Imprime o cabeçalho de comentários deste arquivo, até a primeira linha de código.
    -h | --help)
      awk 'NR>1 && /^#/ {sub(/^# ?/, ""); print; next} NR>1 {exit}' "${BASH_SOURCE[0]}"
      exit 0
      ;;
    *) echo "Argumento desconhecido: $1" >&2; exit 2 ;;
  esac
  shift
done

CC_BLOCO="$(validar_nota CC_BLOCO "$CC_BLOCO" "A B C D E F")" || exit $?
CC_MODULO="$(validar_nota CC_MODULO "$CC_MODULO" "A B C D E F")" || exit $?
CC_MEDIA="$(validar_nota CC_MEDIA "$CC_MEDIA" "A B C D E F")" || exit $?
MI_MINIMO="$(validar_nota MI_MINIMO "$MI_MINIMO" "A B C")" || exit $?

if ! [[ -x "$PY" ]] && ! command -v "$PY" >/dev/null 2>&1; then
  echo "ERRO: Python não encontrado em '$PY'. Defina PY=/caminho/do/python." >&2
  exit 1
fi

cd "$RAIZ"

if [[ "$ALVO" == "tudo" || "$ALVO" == "relatorio" ]]; then
  echo "===> Complexidade ciclomática por bloco (radon cc)"
  # -s mostra o número junto da nota; -a acrescenta a média no fim;
  # --total-average conta também os blocos que o filtro de nota esconderia.
  "$PY" -m radon cc "${ALVOS[@]}" -s -a --total-average

  echo ""
  echo "===> Índice de manutenibilidade por arquivo (radon mi)"
  # --sort coloca os piores arquivos primeiro, que é onde se olha.
  "$PY" -m radon mi "${ALVOS[@]}" -s --sort
fi

if [[ "$ALVO" == "relatorio" ]]; then
  exit 0
fi

echo ""
echo "===> Limiares"
FALHAS=()

# O xenon reimplementa só o gate: lê as mesmas notas do radon e devolve
# código de saída != 0 quando algum limiar é estourado.
echo "-- CC: bloco <= $CC_BLOCO, módulo <= $CC_MODULO, média <= $CC_MEDIA (xenon)"
if "$PY" -m xenon "${ALVOS[@]}" \
  --max-absolute "$CC_BLOCO" \
  --max-modules "$CC_MODULO" \
  --max-average "$CC_MEDIA" \
  --paths-in-front; then
  echo "OK"
else
  FALHAS+=("complexidade ciclomática")
fi

# O `radon mi` não tem código de saída de reprovação: `--min` só filtra o que
# aparece. Então o gate é "a lista dos arquivos nota $MI_MINIMO ou pior tem que
# vir vazia" — se vier com algo, são exatamente os arquivos a corrigir.
echo ""
echo "-- MI: nenhum arquivo em $MI_MINIMO ou pior (radon mi)"
RUINS="$("$PY" -m radon mi "${ALVOS[@]}" -s --sort --min "$MI_MINIMO" 2>&1)"
# Se o radon em si falhar, a lista também vem vazia; sem checar o código de
# saída o gate passaria em silêncio, que é justamente o que ele existe para evitar.
RC=$?
if ((RC != 0)); then
  echo "$RUINS"
  FALHAS+=("índice de manutenibilidade (o radon falhou, código $RC)")
elif [[ -z "$RUINS" ]]; then
  echo "OK"
else
  echo "$RUINS"
  FALHAS+=("índice de manutenibilidade")
fi

echo ""
if ((${#FALHAS[@]})); then
  echo "Code smells acima dos limiares em:"
  printf -- '  - %s\n' "${FALHAS[@]}"
  exit 1
fi
echo "Nenhum code smell acima dos limiares."
