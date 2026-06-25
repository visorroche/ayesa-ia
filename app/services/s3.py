from functools import lru_cache
from pathlib import Path

from app.core.config import settings


@lru_cache
def _client():
    import boto3

    return boto3.client(
        "s3",
        region_name=settings.aws_default_region,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key or None,
        aws_session_token=settings.aws_session_token or None,
    )


def baixar_arquivo(s3_key: str) -> bytes:
    """
    Baixa um arquivo do S3 e retorna os bytes.
    Se settings.pasta_local estiver configurado, lê do disco local
    (modo padrão deste MVP, sem precisar de acesso ao S3).
    """
    if settings.pasta_local:
        caminho = Path(settings.pasta_local) / s3_key
        if not caminho.exists():
            caminho = Path(settings.pasta_local) / Path(s3_key).name
        if not caminho.exists():
            raise FileNotFoundError(
                f"Arquivo não encontrado em pasta_local: {caminho}"
            )
        return caminho.read_bytes()

    if not settings.aws_s3_bucket:
        raise FileNotFoundError(
            "AWS_S3_BUCKET não configurado e PASTA_LOCAL vazio — "
            "não há de onde baixar o arquivo."
        )

    try:
        resposta = _client().get_object(Bucket=settings.aws_s3_bucket, Key=s3_key)
        return resposta["Body"].read()
    except _client().exceptions.NoSuchKey as exc:
        raise FileNotFoundError(
            f"Arquivo não encontrado no S3: s3://{settings.aws_s3_bucket}/{s3_key}"
        ) from exc
