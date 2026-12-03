def calcular_total(itens):
    total = 0
    for item in itens:
        if item.ativo:
            total += item.valor * item.quantidade
    desconto = total * 0.1
    return total - desconto


# Peso de cada condição no escore de risco da anamnese.
#
# Tabela em vez de uma cadeia de `if`: acrescentar condição passa a ser editar
# dados, e não ramificar código. Era essa cadeia que levava a função à
# complexidade ciclomática 15 (nota C), reprovada pelo job `Code smells`.
PESOS_POR_CONDICAO = {
    "fumante": 2,
    "gestante": 3,
    "diabetes": 3,
    "hipertensao": 2,
    "alergia_anestesico": 4,
    "uso_isotretinoina": 4,
    "marcapasso": 5,
    "cancer_ativo": 5,
    "cicatrizacao_lenta": 2,
}

# Escore mínimo de cada classificação, da mais grave para a menos.
# A ordem importa: vale a primeira faixa que o escore alcança.
FAIXAS_DE_RISCO = (
    (10, "proibido"),
    (6, "alto"),
    (3, "moderado"),
)

IDADE_IDOSA = 65
IDADE_MENOR = 16


def classificar_risco(ficha):
    """Classifica o risco do procedimento a partir das respostas da anamnese."""
    escore = sum(peso for condicao, peso in PESOS_POR_CONDICAO.items() if ficha.get(condicao))
    escore += _peso_da_idade(ficha.get("idade", 0))

    for minimo, classificacao in FAIXAS_DE_RISCO:
        if escore >= minimo:
            return classificacao
    return "baixo"


def _peso_da_idade(idade):
    """Extremos de idade somam risco; a faixa do meio não soma nada."""
    if idade > IDADE_IDOSA:
        return 2
    if idade < IDADE_MENOR:
        return 3
    return 0
