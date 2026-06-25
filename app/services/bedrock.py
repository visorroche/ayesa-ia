import base64
import io
import json
from functools import lru_cache

from loguru import logger
from PIL import Image
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings

MAX_TOKENS = 1024
TEMPERATURE = 0.0

# Anthropic recomenda pelo menos ~1568px no lado maior para OCR confiável.
# Fotos de celular de documentos às vezes chegam bem menores (ex.: 640x480),
# o que faz texto pequeno (CPF, números) ficar ilegível para o modelo mesmo
# quando um humano consegue ler ampliando a imagem na tela.
RESOLUCAO_MINIMA = 1568


def _upscale_se_necessario(image_bytes: bytes, mime_type: str) -> bytes:
    if mime_type == "application/pdf":
        return image_bytes

    imagem = Image.open(io.BytesIO(image_bytes))
    lado_maior = max(imagem.size)
    if lado_maior >= RESOLUCAO_MINIMA:
        return image_bytes

    fator = RESOLUCAO_MINIMA / lado_maior
    novo_tamanho = (round(imagem.width * fator), round(imagem.height * fator))
    imagem = imagem.convert("RGB").resize(novo_tamanho, Image.LANCZOS)

    buffer = io.BytesIO()
    formato = "PNG" if mime_type == "image/png" else "JPEG"
    imagem.save(buffer, format=formato)
    return buffer.getvalue()


@lru_cache
def _client():
    import boto3

    return boto3.client(
        "bedrock-runtime",
        region_name=settings.aws_default_region,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key or None,
        aws_session_token=settings.aws_session_token or None,
    )


@lru_cache
def _langfuse():
    if not settings.langfuse_public_key:
        return None
    from langfuse import Langfuse

    return Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )


def _parse_json(texto: str) -> dict:
    inicio = texto.find("{")
    fim = texto.rfind("}") + 1
    if inicio == -1 or fim <= inicio:
        raise ValueError(f"Resposta do modelo não contém JSON válido: {texto!r}")
    return json.loads(texto[inicio:fim])


def _invocar(body: dict, trace_name: str, trace_id: str) -> dict:
    trace = None
    langfuse = _langfuse()
    if langfuse:
        trace = langfuse.trace(name=trace_name, input={"trace_id": trace_id})

    resposta = _client().invoke_model(
        modelId=settings.bedrock_model_id,
        body=json.dumps(body),
        contentType="application/json",
        accept="application/json",
    )
    conteudo = json.loads(resposta["body"].read())["content"][0]["text"]
    resultado = _parse_json(conteudo)

    if trace:
        trace.update(output=resultado)

    return resultado


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def extrair_de_imagem(
    image_bytes: bytes, mime_type: str, prompt: str, trace_id: str = ""
) -> dict:
    """
    Envia imagem para Claude via Bedrock (visão nativa base64).
    mime_type: "image/jpeg" | "image/png" | "application/pdf"
    Retorna dict parseado do JSON que o modelo responde.
    """
    image_bytes = _upscale_se_necessario(image_bytes, mime_type)
    image_b64 = base64.standard_b64encode(image_bytes).decode("utf-8")
    # PDF usa o content block "document" (Messages API); imagens usam "image".
    tipo_bloco = "document" if mime_type == "application/pdf" else "image"
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": MAX_TOKENS,
        "temperature": TEMPERATURE,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": tipo_bloco,
                        "source": {
                            "type": "base64",
                            "media_type": mime_type,
                            "data": image_b64,
                        },
                    },
                    {"type": "text", "text": prompt},
                ],
            }
        ],
    }
    logger.debug(f"Bedrock (imagem) trace_id={trace_id} mime={mime_type}")
    return _invocar(body, "bedrock-imagem", trace_id)


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def extrair_de_texto(texto: str, prompt: str, trace_id: str = "") -> dict:
    """
    Envia texto (transcrição de áudio) para Claude via Bedrock.
    Retorna dict parseado do JSON que o modelo responde.
    """
    body = {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": MAX_TOKENS,
        "temperature": TEMPERATURE,
        "messages": [
            {"role": "user", "content": f"{prompt}\n\nTexto:\n{texto}"}
        ],
    }
    logger.debug(f"Bedrock (texto) trace_id={trace_id}")
    return _invocar(body, "bedrock-texto", trace_id)
