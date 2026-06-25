"""
DN001 — Chubb Seguros | Canais Presenciais
Arquivos (pasta flat): CBRS{id}_rg.jpeg, _cpf.jpeg, _conta.jpeg, _proposta.jpeg
"""

from loguru import logger

from app.output.writer import ResultSink
from app.services import bedrock, referencia, s3
from app.validation.engine import calcular_resultado

DEMANDA = "DN001"

PROMPT_RG = """Analise este documento (pode ser carteira de identidade, CNH,
certidão de nascimento/casamento ou qualquer outro documento civil — não
assuma um formato específico). Procure nome, CPF e data de nascimento em
qualquer parte da imagem, mesmo que o documento não seja uma carteira de
identidade tradicional. O CPF nem sempre vem rotulado como "CPF": procure
por qualquer número no formato 000.000.000-00 no documento (às vezes aparece
sozinho, perto do campo "Doc Origem" ou abaixo dele, ou em um campo rotulado
de outra forma) e use-o como cpf.
Retorne SOMENTE JSON válido sem explicações:
{"nome": "primeiro nome", "sobrenome": "sobrenome(s)", "cpf": "000.000.000-00 ou null", "rg": "número sem pontuação ou null", "data_nascimento": "DD/MM/AAAA ou null"}"""

PROMPT_CONTA = """Analise esta conta de energia.
Retorne SOMENTE JSON válido:
{"nome_titular": "nome na conta", "conta_contrato": "número ou null"}"""

PROMPT_PROPOSTA = """Analise esta proposta ou termo de autorização.
Retorne SOMENTE JSON válido:
{"cliente": "nome completo", "cpf": "000.000.000-00 ou null", "conta_contrato": "número ou null", "numero_proposta": "número ou null", "numero_sorte": "número ou null", "data_nascimento": "DD/MM/AAAA ou null", "telefone": "número ou null", "consentimento_lgpd": "sim ou null"}"""

PROMPT_FIRMA = """Há assinaturas nesta imagem? Compare-as.
Retorne SOMENTE JSON válido:
{"coincidencia": "ALTA|MEDIA|BAIXA|NENHUMA", "son_iguales": true|false}"""

REGRAS = {
    "nome": {"tipo": "critico", "matcher": "nome_match"},
    "cpf": {"tipo": "critico", "matcher": "cpf_match"},
    "conta_contrato": {"tipo": "critico", "matcher": "exact_match"},
    "consentimento_lgpd": {"tipo": "critico", "matcher": "exact_match"},
    "sobrenome": {"tipo": "flexivel", "matcher": "fuzzy_match"},
    "numero_proposta": {"tipo": "flexivel", "matcher": "fuzzy_match"},
}


def _mime(nome_arquivo: str) -> str:
    if nome_arquivo.lower().endswith(".png"):
        return "image/png"
    if nome_arquivo.lower().endswith(".pdf"):
        return "application/pdf"
    return "image/jpeg"


def processar(mensagem: dict, sink: ResultSink) -> dict:
    """Pipeline completo para uma evidência DN001."""
    evidencia_id = mensagem["evidencia_id"]
    ref = mensagem.get("referencia")  # None = sem gabarito ainda
    arquivos = mensagem["arquivos"]

    # gabarito costuma trazer só o nome completo (ex.: "JORGE HUMBERTO
    # FERREIRA"); deriva o sobrenome de referência removendo o primeiro nome,
    # para poder comparar com o sobrenome extraído dos documentos.
    if ref and ref.get("nome") and not ref.get("sobrenome"):
        partes = ref["nome"].split(maxsplit=1)
        if len(partes) > 1:
            ref = {**ref, "sobrenome": partes[1]}

    campos_extraidos: dict = {}

    # _rg primeiro; _cpf depois (quando existir) sobrescreve — na prática o
    # documento de CPF costuma estar mais legível que o RG nas amostras.
    for chave_arquivo in ("arquivo_rg", "arquivo_cpf"):
        if chave_arquivo not in arquivos:
            continue
        img = s3.baixar_arquivo(referencia.caminho_arquivo(DEMANDA, arquivos[chave_arquivo]))
        dados = bedrock.extrair_de_imagem(img, _mime(arquivos[chave_arquivo]), PROMPT_RG, trace_id=evidencia_id)
        novos = dict(
            nome=" ".join(filter(None, [dados.get("nome"), dados.get("sobrenome")])).strip() or dados.get("nome"),
            sobrenome=dados.get("sobrenome"),
            cpf=dados.get("cpf"),
            rg=dados.get("rg"),
            data_nascimento=dados.get("data_nascimento"),
        )
        # não deixa um documento sem o campo (ex.: _cpf.jpeg sem "nome") apagar
        # um valor já extraído com sucesso do documento anterior (ex.: _rg.jpeg).
        for campo, valor in novos.items():
            if valor is not None:
                campos_extraidos[campo] = valor

    if "arquivo_conta" in arquivos:
        img = s3.baixar_arquivo(referencia.caminho_arquivo(DEMANDA, arquivos["arquivo_conta"]))
        dados = bedrock.extrair_de_imagem(img, _mime(arquivos["arquivo_conta"]), PROMPT_CONTA, trace_id=evidencia_id)
        campos_extraidos.setdefault("conta_contrato", dados.get("conta_contrato"))

    if "arquivo_proposta" in arquivos:
        img = s3.baixar_arquivo(referencia.caminho_arquivo(DEMANDA, arquivos["arquivo_proposta"]))
        dados = bedrock.extrair_de_imagem(img, _mime(arquivos["arquivo_proposta"]), PROMPT_PROPOSTA, trace_id=evidencia_id)
        campos_extraidos.setdefault("conta_contrato", dados.get("conta_contrato"))
        campos_extraidos.update(
            numero_proposta=dados.get("numero_proposta"),
            numero_sorte=dados.get("numero_sorte"),
            telefone=dados.get("telefone"),
            consentimento_lgpd=dados.get("consentimento_lgpd"),
        )

        dados_firma = bedrock.extrair_de_imagem(img, _mime(arquivos["arquivo_proposta"]), PROMPT_FIRMA, trace_id=evidencia_id)
        campos_extraidos["coincidencia_firma"] = dados_firma.get("coincidencia")
        campos_extraidos["firma_son_iguales"] = dados_firma.get("son_iguales")

    resultado = calcular_resultado(campos_extraidos, ref, REGRAS)
    sink.enviar(DEMANDA, evidencia_id, resultado)
    return resultado


def processar_lote(sink: ResultSink) -> list[dict]:
    """Processa todas as evidências DN001 com mensagem disponível na pasta local."""
    pendentes = referencia.listar_pendentes(DEMANDA)
    logger.info(f"{DEMANDA} — {len(pendentes)} evidência(s) encontradas")

    resultados = []
    for evidencia_id in pendentes:
        try:
            mensagem = referencia.carregar_mensagem(DEMANDA, evidencia_id)
            resultados.append(processar(mensagem, sink))
        except Exception as e:
            logger.error(f"{DEMANDA} — erro em {evidencia_id}: {e}")
    return resultados
