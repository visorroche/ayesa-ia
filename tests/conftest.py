import pytest
from unittest.mock import patch


@pytest.fixture(autouse=True)
def mock_bedrock():
    with patch("app.services.bedrock.extrair_de_imagem") as m:
        m.return_value = {
            "nome": "JOAO",
            "sobrenome": "SILVA",
            "cpf": "123.456.789-00",
            "rg": "1234567",
            "data_nascimento": "01/01/1980",
        }
        yield m
