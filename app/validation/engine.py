from app.validation.matchers import (
    aceite_match,
    cpf_match,
    exact_match,
    fuzzy_match,
    nome_match,
)

MATCHERS = {
    "exact_match": exact_match,
    "fuzzy_match": fuzzy_match,
    "cpf_match": cpf_match,
    "aceite_match": aceite_match,
    "nome_match": nome_match,
}


def calcular_resultado(campos_extraidos: dict, referencia: dict, regras: dict) -> dict:
    """
    regras: { "nome": {"tipo": "critico", "matcher": "nome_match"}, ... }

    Por padrão, o campo é comparado com a referência usando a mesma chave
    (ex: campos_extraidos["nome"] vs referencia["nome"]). Quando o nome do
    campo extraído é diferente do nome do campo na referência (ex: "nome_doc"
    extraído de um documento, mas a referência só tem "nome"), informe
    "campo_referencia" na regra: {"tipo": ..., "matcher": ..., "campo_referencia": "nome"}.

    Calcula acurácia baseada APENAS nos campos críticos.
    Campos flexíveis são registrados mas não afetam o resultado.

    Thresholds: conforme >= 0.8, inconclusivo >= 0.6, nao_conforme < 0.6
    """
    referencia = referencia or {}
    detalhes: dict[str, dict] = {}
    total_criticos = 0
    acerto_criticos = 0.0

    for campo, config in regras.items():
        matcher = MATCHERS[config["matcher"]]
        extraido = campos_extraidos.get(campo)
        campo_referencia = config.get("campo_referencia", campo)

        if config["matcher"] == "aceite_match":
            score = matcher(extraido)
        else:
            score = matcher(extraido, referencia.get(campo_referencia))

        detalhes[campo] = {
            "extraido": extraido,
            "referencia": referencia.get(campo_referencia),
            "score": round(score, 4),
            "tipo": config["tipo"],
        }

        if config["tipo"] == "critico":
            total_criticos += 1
            acerto_criticos += score

    acuracia = round(acerto_criticos / total_criticos, 4) if total_criticos else 0.0

    if acuracia >= 0.8:
        status = "conforme"
    elif acuracia >= 0.6:
        status = "inconclusivo"
    else:
        status = "nao_conforme"

    return {"status": status, "acuracia": acuracia, "campos": detalhes}
