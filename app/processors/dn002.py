"""
DN002 — Cartão de Todos | Call Center
Arquivos (planilha amostra_CT.xlsx + mp3/pdf):
  mp3 com "_AUT_" no nome → autorização (aceite verbal aqui)
  mp3 com "_POV_" no nome → proposta de venda
  pdf/imagem com "_DOC_"  → documento de identidade

NOTA: a transcrição via AWS Transcribe exige que o áudio esteja em S3
(AWS_S3_BUCKET configurado). Em modo 100% local (sem bucket), a etapa de
áudio é pulada e o resultado reflete apenas o que foi extraído do documento.
"""

from pathlib import Path

from loguru import logger

from app.core.config import settings
from app.output.writer import ResultSink
from app.services import bedrock, referencia, s3, transcribe
from app.validation.engine import calcular_resultado
from app.validation.matchers import aceite_match

DEMANDA = "DN002"

PROMPT_AUDIO = """Transcrição de ligação de call center. Extraia e retorne SOMENTE JSON:
{"nome": "nome mencionado ou null", "cpf": "CPF mencionado ou null", "conta_contrato": "número de conta ou null", "codigo_instalacao": "número de instalação ou null"}"""

PROMPT_DOC = """Analise este documento de identidade (RG, CNH ou CPF).
Retorne SOMENTE JSON válido:
{"nome": "nome completo", "cpf": "000.000.000-00 ou null"}"""

REGRAS = {
    "nome": {"tipo": "critico", "matcher": "nome_match"},
    "cpf": {"tipo": "critico", "matcher": "cpf_match"},
    "conta_contrato": {"tipo": "critico", "matcher": "exact_match"},
    "aceite_verbal": {"tipo": "critico", "matcher": "aceite_match"},
    "nome_doc": {"tipo": "flexivel", "matcher": "nome_match", "campo_referencia": "nome"},
    "cpf_doc": {"tipo": "flexivel", "matcher": "cpf_match", "campo_referencia": "cpf"},
}


def _mime(nome_arquivo: str) -> str:
    sufixo = nome_arquivo.lower().rsplit(".", 1)[-1]
    return {"pdf": "application/pdf", "png": "image/png"}.get(sufixo, "image/jpeg")


def processar(mensagem: dict, sink: ResultSink) -> dict:
    """Pipeline completo para uma evidência DN002."""
    evidencia_id = mensagem["evidencia_id"]
    ref = mensagem.get("referencia")  # None = sem gabarito ainda
    arquivos = mensagem["arquivos"]

    campos_extraidos: dict = {}

    if "arquivo_doc" in arquivos:
        doc_bytes = s3.baixar_arquivo(referencia.caminho_arquivo(DEMANDA, arquivos["arquivo_doc"]))
        dados_doc = bedrock.extrair_de_imagem(
            doc_bytes, _mime(arquivos["arquivo_doc"]), PROMPT_DOC, trace_id=evidencia_id
        )
        campos_extraidos["nome_doc"] = dados_doc.get("nome")
        campos_extraidos["cpf_doc"] = dados_doc.get("cpf")

    if "arquivo_aut" in arquivos and settings.aws_s3_bucket:
        try:
            job_name = f"dn002-{evidencia_id}-{Path(arquivos['arquivo_aut']).stem}"
            texto = transcribe.transcrever(
                referencia.caminho_arquivo(DEMANDA, arquivos["arquivo_aut"]), job_name
            )
            dados_audio = bedrock.extrair_de_texto(texto, PROMPT_AUDIO, trace_id=evidencia_id)
            campos_extraidos["nome"] = dados_audio.get("nome")
            campos_extraidos["cpf"] = dados_audio.get("cpf")
            campos_extraidos["conta_contrato"] = dados_audio.get("conta_contrato")
            campos_extraidos["aceite_verbal"] = texto if aceite_match(texto) else None
        except Exception as e:
            logger.warning(f"{DEMANDA} {evidencia_id} — falha ao transcrever áudio: {e}")
    elif "arquivo_aut" in arquivos:
        logger.warning(
            f"{DEMANDA} {evidencia_id} — AWS_S3_BUCKET não configurado, "
            "pulando transcrição de áudio (precisa do arquivo em S3)."
        )

    resultado = calcular_resultado(campos_extraidos, ref, REGRAS)
    sink.enviar(DEMANDA, evidencia_id, resultado)
    return resultado


def processar_lote(sink: ResultSink) -> list[dict]:
    """Processa todas as evidências DN002 com mensagem disponível na pasta local."""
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
