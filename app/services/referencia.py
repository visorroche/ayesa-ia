"""
Carrega a "mensagem de processamento" de uma evidência: gabarito (referência)
+ caminhos dos arquivos, tudo em um único JSON.

Hoje essa mensagem é lida de um arquivo local em
settings.pasta_local/{demanda.lower()}/{evidencia_id}.json. No futuro, a
mesma estrutura de dict vai chegar como body de uma mensagem SQS — o
consumer só precisa deserializar o JSON e passar o dict para o processor,
sem nenhuma mudança na lógica de processamento.

Formato esperado do JSON:
{
  "evidencia_id": "CBRS002016",
  "demanda": "DN001",
  "referencia": { ... } | null,   // null = ainda sem gabarito disponível
  "arquivos": { "arquivo_rg": "CBRS002016_rg.jpeg", ... }
}

Os arquivos referenciados em "arquivos" ficam na mesma pasta do JSON
(settings.pasta_local/{demanda.lower()}/).
"""

import json
from pathlib import Path

from app.core.config import settings


def _pasta(demanda: str) -> Path:
    if not settings.pasta_local:
        raise ValueError("PASTA_LOCAL não configurado")
    return Path(settings.pasta_local) / demanda.lower()


def carregar_mensagem(demanda: str, evidencia_id: str) -> dict:
    """
    Carrega a mensagem de processamento do arquivo local
    settings.pasta_local/{demanda.lower()}/{evidencia_id}.json.
    Levanta FileNotFoundError se não encontrar.
    """
    caminho = _pasta(demanda) / f"{evidencia_id}.json"
    if not caminho.exists():
        raise FileNotFoundError(f"Mensagem não encontrada: {caminho}")
    return json.loads(caminho.read_text(encoding="utf-8"))


def caminho_arquivo(demanda: str, nome_arquivo: str) -> str:
    """
    Monta o caminho relativo a settings.pasta_local para um arquivo citado
    em mensagem["arquivos"], para ser passado a services.s3.baixar_arquivo().
    """
    return f"{demanda.lower()}/{nome_arquivo}"


def descobrir_arquivos(demanda: str, evidencia_id: str) -> dict[str, str]:
    """
    Descobre automaticamente os arquivos de uma evidência pela convenção de
    nome "{evidencia_id}_{tipo}.{ext}" dentro de settings.pasta_local/{demanda.lower()}/.
    Ex: CBRS002016_cpf.jpeg → {"arquivo_cpf": "CBRS002016_cpf.jpeg"}.

    Usado quando a mensagem (instrucoes.json manual) não traz "arquivos"
    explicitamente — só demanda/evidencia_id (+ gabarito opcional).
    """
    pasta = _pasta(demanda)
    arquivos: dict[str, str] = {}
    if not pasta.exists():
        return arquivos
    prefixo = f"{evidencia_id}_"
    for arquivo in pasta.glob(f"{prefixo}*.*"):
        tipo = arquivo.stem[len(prefixo):]
        arquivos[f"arquivo_{tipo}"] = arquivo.name
    return arquivos


def listar_pendentes(demanda: str) -> list[str]:
    """Retorna os evidencia_ids com mensagem (.json) disponível na pasta local."""
    pasta = _pasta(demanda)
    if not pasta.exists():
        return []
    return sorted(p.stem for p in pasta.glob("*.json"))
