"""
DN005 — APAE | Áudio WAV
Estrutura: amostra_APAE/06_lote_apae/{conta_contrato}/{timestamp}.wav

NOTA: a transcrição via AWS Transcribe exige que o áudio esteja em S3
(AWS_S3_BUCKET configurado). Sem bucket, o processamento é pulado e
registrado como erro no lote (não há documento para extrair, só o áudio).
"""

from loguru import logger

from app.core.config import settings
from app.output.writer import ResultSink
from app.services import bedrock, referencia, transcribe
from app.validation.engine import calcular_resultado
from app.validation.matchers import aceite_match

DEMANDA = "DN005"

PROMPT_AUDIO_APAE = """Transcrição de áudio de confirmação de doação/desconto.
Extraia e retorne SOMENTE JSON válido:
{"nome": "nome do cliente ou null", "cpf": "CPF ou null", "valor": "valor mencionado ou null"}"""

REGRAS = {
    "nome": {"tipo": "critico", "matcher": "nome_match"},
    "cpf": {"tipo": "critico", "matcher": "cpf_match"},
    "aceite_verbal": {"tipo": "critico", "matcher": "aceite_match"},
    "valor": {"tipo": "flexivel", "matcher": "fuzzy_match"},
}


def processar(mensagem: dict, sink: ResultSink) -> dict:
    """Pipeline completo para uma evidência DN005 (conta_contrato)."""
    evidencia_id = mensagem["evidencia_id"]
    ref = mensagem.get("referencia")  # None = sem gabarito ainda
    arquivos = mensagem["arquivos"]

    if not settings.aws_s3_bucket:
        raise RuntimeError(
            "AWS_S3_BUCKET não configurado — Transcribe precisa do áudio em S3."
        )
    if "arquivo_wav" not in arquivos:
        raise FileNotFoundError(f"Nenhum WAV encontrado para {evidencia_id}")

    job_name = f"dn005-{evidencia_id}"
    texto = transcribe.transcrever(
        referencia.caminho_arquivo(DEMANDA, arquivos["arquivo_wav"]), job_name
    )
    dados = bedrock.extrair_de_texto(texto, PROMPT_AUDIO_APAE, trace_id=evidencia_id)

    campos_extraidos = {
        "nome": dados.get("nome"),
        "cpf": dados.get("cpf"),
        "valor": dados.get("valor"),
        "aceite_verbal": texto if aceite_match(texto) else None,
    }

    resultado = calcular_resultado(campos_extraidos, ref, REGRAS)
    sink.enviar(DEMANDA, evidencia_id, resultado)
    return resultado


def processar_lote(sink: ResultSink) -> list[dict]:
    """Processa todas as evidências DN005 com mensagem disponível na pasta local."""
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
