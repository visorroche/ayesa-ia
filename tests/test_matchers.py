from app.validation.matchers import (
    aceite_match,
    cpf_match,
    exact_match,
    fuzzy_match,
    nome_match,
)


def test_exact_match_igual_ignorando_case_e_espacos():
    assert exact_match(" Joao ", "joao") == 1.0


def test_exact_match_diferente():
    assert exact_match("Joao", "Maria") == 0.0


def test_cpf_match_3_primeiros_digitos():
    assert cpf_match("123.456.789-00", "123.999.999-99") == 1.0


def test_cpf_match_digitos_diferentes():
    assert cpf_match("123.456.789-00", "999.456.789-00") == 0.0


def test_aceite_match_verbal_positivo():
    assert aceite_match("Sim, eu autorizo a cobrança") == 1.0


def test_aceite_match_verbal_negativo():
    assert aceite_match("não tenho interesse") == 0.0


def test_nome_match_abreviacao_sobrenome():
    score = nome_match("Joao Silva Santos", "Joao Silva")
    assert score == 0.8


def test_nome_match_nome_completamente_diferente():
    assert nome_match("Joao Silva", "Maria Souza") == 0.0


def test_fuzzy_match_similar():
    assert fuzzy_match("Joao Silva", "Joao Silva") == 1.0
