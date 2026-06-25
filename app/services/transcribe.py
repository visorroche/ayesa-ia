import json
import time
import urllib.request
from functools import lru_cache

from loguru import logger

from app.core.config import settings

POLL_SECONDS = 5
TIMEOUT_SECONDS = 15 * 60


@lru_cache
def _client():
    import boto3

    return boto3.client(
        "transcribe",
        region_name=settings.aws_default_region,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key or None,
        aws_session_token=settings.aws_session_token or None,
    )


def transcrever(s3_key: str, job_name: str) -> str:
    """
    Submete arquivo de áudio (MP3/WAV) ao AWS Transcribe.
    Aguarda conclusão (polling a cada 5s) e retorna o texto completo.

    Requer que o arquivo já esteja em s3://{AWS_S3_BUCKET}/{s3_key} —
    o Transcribe não aceita arquivo local direto.
    """
    formato = s3_key.rsplit(".", 1)[-1].lower()
    if formato not in ("mp3", "wav"):
        raise ValueError(f"Formato de áudio não suportado: {formato}")

    s3_uri = f"s3://{settings.aws_s3_bucket}/{s3_key}"
    client = _client()

    try:
        client.delete_transcription_job(TranscriptionJobName=job_name)
    except Exception:
        pass

    client.start_transcription_job(
        TranscriptionJobName=job_name,
        Media={"MediaFileUri": s3_uri},
        MediaFormat=formato,
        LanguageCode="pt-BR",
        Settings={"ShowSpeakerLabels": False},
    )

    decorrido = 0
    while True:
        resposta = client.get_transcription_job(TranscriptionJobName=job_name)
        status = resposta["TranscriptionJob"]["TranscriptionJobStatus"]
        if status == "COMPLETED":
            break
        if status == "FAILED":
            motivo = resposta["TranscriptionJob"].get("FailureReason", "desconhecido")
            raise RuntimeError(f"Transcribe falhou: {job_name} — {motivo}")
        if decorrido >= TIMEOUT_SECONDS:
            raise TimeoutError(f"Transcribe excedeu o tempo limite: {job_name}")
        logger.debug(f"Transcribe {job_name}: status={status}, aguardando...")
        time.sleep(POLL_SECONDS)
        decorrido += POLL_SECONDS

    url = resposta["TranscriptionJob"]["Transcript"]["TranscriptFileUri"]
    with urllib.request.urlopen(url) as r:
        dados = json.load(r)

    return dados["results"]["transcripts"][0]["transcript"]
