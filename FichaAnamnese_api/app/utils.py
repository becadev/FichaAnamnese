def calcular_total(itens):
    total = 0
    for item in itens:
        if item.ativo:
            total += item.valor * item.quantidade
    desconto = total * 0.1
    return total - desconto


# TEMPORÁRIO: função com complexidade alta de propósito, só para ver o job
# `Code smells` reprovando no CI. REMOVER depois que o pipeline falhar.
def classificar_risco(ficha):
    risco = 0
    if ficha.get("fumante"):
        risco += 2
    if ficha.get("gestante"):
        risco += 3
    if ficha.get("diabetes"):
        risco += 3
    if ficha.get("hipertensao"):
        risco += 2
    if ficha.get("alergia_anestesico"):
        risco += 4
    if ficha.get("uso_isotretinoina"):
        risco += 4
    if ficha.get("marcapasso"):
        risco += 5
    if ficha.get("cancer_ativo"):
        risco += 5
    if ficha.get("cicatrizacao_lenta"):
        risco += 2
    if ficha.get("idade", 0) > 65:
        risco += 2
    elif ficha.get("idade", 0) < 16:
        risco += 3
    if risco >= 10:
        return "proibido"
    if risco >= 6:
        return "alto"
    if risco >= 3:
        return "moderado"
    return "baixo"
