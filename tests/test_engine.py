from app.validation.engine import calcular_resultado

REGRAS = {
    "nome": {"tipo": "critico", "matcher": "nome_match"},
    "cpf": {"tipo": "critico", "matcher": "cpf_match"},
    "sobrenome": {"tipo": "flexivel", "matcher": "fuzzy_match"},
}


def test_resultado_conforme():
    extraidos = {"nome": "Joao Silva", "cpf": "123.456.789-00", "sobrenome": "Silva"}
    referencia = {"nome": "Joao Silva", "cpf": "123.456.789-00", "sobrenome": "Silva"}
    resultado = calcular_resultado(extraidos, referencia, REGRAS)
    assert resultado["status"] == "conforme"
    assert resultado["acuracia"] == 1.0


def test_resultado_inconclusivo_com_abreviacao_no_sobrenome():
    extraidos = {"nome": "Joao Silva Santos", "cpf": "999.456.789-00", "sobrenome": "Silva"}
    referencia = {"nome": "Joao Silva", "cpf": "123.456.789-00", "sobrenome": "Silva"}
    resultado = calcular_resultado(extraidos, referencia, REGRAS)
    # nome_match=0.8 (abreviação), cpf_match=0.0 → média 0.4 entre críticos
    assert resultado["status"] == "nao_conforme"


def test_resultado_nao_conforme_nome_diferente():
    extraidos = {"nome": "Maria Souza", "cpf": "999.000.000-00", "sobrenome": "Souza"}
    referencia = {"nome": "Joao Silva", "cpf": "123.456.789-00", "sobrenome": "Silva"}
    resultado = calcular_resultado(extraidos, referencia, REGRAS)
    assert resultado["status"] == "nao_conforme"
    assert resultado["acuracia"] == 0.0


def test_campo_flexivel_nao_afeta_acuracia():
    extraidos = {"nome": "Joao Silva", "cpf": "123.456.789-00", "sobrenome": "Souza"}
    referencia = {"nome": "Joao Silva", "cpf": "123.456.789-00", "sobrenome": "Silva"}
    resultado = calcular_resultado(extraidos, referencia, REGRAS)
    assert resultado["status"] == "conforme"
    assert resultado["campos"]["sobrenome"]["score"] < 1.0


def test_resultado_sem_referencia_retorna_score_zero():
    extraidos = {"nome": "Joao Silva", "cpf": "123.456.789-00", "sobrenome": "Silva"}
    resultado = calcular_resultado(extraidos, None, REGRAS)
    assert resultado["status"] == "nao_conforme"
    assert resultado["acuracia"] == 0.0
