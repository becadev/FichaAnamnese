#!/usr/bin/env bash
# Detecta bugs de segurança no código por análise estática (SAST) com o Bandit.
#
#   ./scripts/seguranca.sh [relatorio|gate|tudo]
#
#   relatorio  lista todos os achados das duas áreas (não falha)
#   gate       aplica os filtros e falha se sobrar algum achado
#   tudo       relatório e depois o gate (padrão)
#
# O que o Bandit faz: percorre a AST de cada arquivo .py e aplica regras com id
# próprio (B1xx-B7xx), cada uma ligada a uma CWE. Ele acha bugs de segurança que
# o Ruff não procura — `subprocess` com `shell=True` (B602, CWE-78), senha
# embutida no código (B105-B107, CWE-259), SQL montado por concatenação (B608,
# CWE-89), `yaml.load` inseguro (B506, CWE-20), hash fraco (B324, CWE-327),
# `verify=False` em requisição TLS (B501, CWE-295), `eval` (B307, CWE-78).
#
# Divisão de papéis com o que já existia:
#
#   ruff check      bugs prováveis e imports/variáveis mortos (famílias F e B)
#   bandit          bugs de segurança (este script)
#   radon/xenon     code smells por métricas (scripts/code-smells.sh)
#   pylint          código duplicado (.pylintrc)
#
# O gate roda em duas passadas, porque o critério não é o mesmo nas duas áreas:
#
#   produção (FichaAnamnese_api/app)
#     nenhum achado é aceito, nenhuma regra é desligada. É o código que vai para
#     a imagem Docker e atende requisição.
#
#   auxiliar (FichaAnamnese_api/tests e scripts)
#     igual, menos as regras de $SKIPS_AUXILIAR — quatro regras que, aqui, só
#     apontam o jeito certo de chamar programa externo:
#
#       B101 assert_used        `assert` é a API do pytest. O aviso existe porque
#                               `python -O` descarta asserts, e teste nunca roda
#                               otimizado.
#       B404 import subprocess  avisa do import em si, não de um uso perigoso.
#       B603 subprocess_without_shell_equals_true
#                               dispara em toda chamada feita com lista de
#                               argumentos — que é justamente a forma segura. A
#                               regra que importa, a B602 (`shell=True`), fica
#                               ligada.
#       B607 start_process_with_partial_path
#                               `git` e `docker` chamados pelo nome nos testes.
#                               Em produção não há chamada externa nenhuma.
#
#     Em produção nada disso é dispensado: se algum dia o `app` chamar
#     `subprocess`, o gate avisa.
#
# Uma exceção pontual se marca no próprio código, com `# nosec BXXX` e o motivo
# ao lado. Assim a dispensa fica visível na revisão, em vez de sumir numa regra
# desligada para o projeto todo.
#
# Filtros, ajustáveis por variável de ambiente:
#
#   SEVERIDADE=low   reprova a partir desta severidade (all|low|medium|high)
#   CONFIANCA=low    reprova a partir desta confiança  (all|low|medium|high)
#   SKIPS_AUXILIAR   regras dispensadas na área auxiliar (ids separados por vírgula)
#
# Requisitos: bandit, de FichaAnamnese_api/requirements-dev.txt.
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${PY:-$RAIZ/.venv/bin/python}"

PRODUCAO=("FichaAnamnese_api/app")
AUXILIAR=("FichaAnamnese_api/tests" "scripts")

SEVERIDADE="${SEVERIDADE:-low}"
CONFIANCA="${CONFIANCA:-low}"
SKIPS_AUXILIAR="${SKIPS_AUXILIAR:-B101,B404,B603,B607}"

# O Bandit aceita o nível só em minúsculas e sai com código 2 em valor inválido,
# mas a mensagem é um traceback do argparse no meio do relatório. Validar aqui
# dá o erro legível e garante que um filtro errado não vire gate passando à toa.
validar_nivel() {
  local nome="$1" valor="${2,,}" permitidos="all low medium high"
  if [[ ! " $permitidos " == *" $valor "* ]]; then
    echo "ERRO: $nome='$2' inválido. Use um destes níveis: $permitidos" >&2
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

SEVERIDADE="$(validar_nivel SEVERIDADE "$SEVERIDADE")" || exit $?
CONFIANCA="$(validar_nivel CONFIANCA "$CONFIANCA")" || exit $?

if ! [[ -x "$PY" ]] && ! command -v "$PY" >/dev/null 2>&1; then
  echo "ERRO: Python não encontrado em '$PY'. Defina PY=/caminho/do/python." >&2
  exit 1
fi

cd "$RAIZ"

# -r entra nas subpastas; sem ele o Bandit só leria arquivos passados um a um.
bandit_em() {
  local -n alvos="$1"
  shift
  "$PY" -m bandit -r "${alvos[@]}" \
    --severity-level "$SEVERIDADE" \
    --confidence-level "$CONFIANCA" \
    "$@"
}

if [[ "$ALVO" == "tudo" || "$ALVO" == "relatorio" ]]; then
  echo "===> Achados em produção: ${PRODUCAO[*]} (bandit)"
  # --exit-zero: no relatório o código de saída não importa, quem reprova é o gate.
  bandit_em PRODUCAO --exit-zero

  echo ""
  echo "===> Achados em testes e scripts: ${AUXILIAR[*]} (bandit, sem $SKIPS_AUXILIAR)"
  bandit_em AUXILIAR --skip "$SKIPS_AUXILIAR" --exit-zero
fi

if [[ "$ALVO" == "relatorio" ]]; then
  exit 0
fi

echo ""
echo "===> Gate (severidade >= $SEVERIDADE, confiança >= $CONFIANCA)"
FALHAS=()

# -q (quiet) deixa só o relatório dos achados: passando, não imprime nada.
# O Bandit sai com 1 quando sobra achado e com 2 quando ele próprio falhou
# (alvo inexistente, regra desconhecida em --skip). Os dois casos reprovam.
echo "-- produção: ${PRODUCAO[*]}, nenhuma regra desligada"
if bandit_em PRODUCAO -q; then
  echo "OK"
else
  FALHAS+=("produção (${PRODUCAO[*]})")
fi

echo ""
echo "-- auxiliar: ${AUXILIAR[*]}, sem $SKIPS_AUXILIAR"
if bandit_em AUXILIAR --skip "$SKIPS_AUXILIAR" -q; then
  echo "OK"
else
  FALHAS+=("auxiliar (${AUXILIAR[*]})")
fi

echo ""
if ((${#FALHAS[@]})); then
  echo "Bugs de segurança encontrados em:"
  printf -- '  - %s\n' "${FALHAS[@]}"
  echo ""
  echo "Cada achado traz o id da regra (BXXX), a CWE e o link da documentação."
  echo "Corrija, ou — se for falso positivo — marque a linha com '# nosec BXXX' e o motivo."
  exit 1
fi
echo "Nenhum bug de segurança encontrado."
