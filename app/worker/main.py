"""
Entry point do worker (MVP).

Uso:
    python -m app.worker.main DN001                # processa todas as mensagens (.json) da demanda
    python -m app.worker.main DN001 CBRS002016      # processa só essa evidência
    python -m app.worker.main --instrucoes instrucoes.json   # processa só o que está no arquivo

Formato de instrucoes.json (lista de "ordens de serviço" manuais). Além de
demanda/numero_proposta, qualquer outra chave do item é tratada como campo de
gabarito (referência) — útil para testar rapidamente sem precisar criar um
arquivo de mensagem completo. Os arquivos são descobertos automaticamente
pela convenção de nome "{numero_proposta}_{tipo}.ext" na pasta da demanda:
    [
      {
        "demanda": "DN001",
        "numero_proposta": "CBRS002016",
        "nome": "JORGE HUMBERTO FERREIRA",
        "cpf": "254.317.305-68",
        "rg": "01.879.967-17",
        "data_nascimento": "23/04/1962"
      }
    ]

Usa sempre TxtSink (única implementação de ResultSink por enquanto).
"""

import json
import sys
from pathlib import Path

from app.core import logging  # noqa: F401  (configura os handlers do loguru)
from app.output.writer import ResultSink, TxtSink
from app.services import referencia
from loguru import logger

PROCESSORS = {}


def _processor(demanda: str):
    if demanda not in PROCESSORS:
        if demanda == "DN001":
            from app.processors import dn001 as modulo
        elif demanda == "DN002":
            from app.processors import dn002 as modulo
        elif demanda == "DN005":
            from app.processors import dn005 as modulo
        else:
            raise ValueError(f"Demanda não suportada: {demanda}")
        PROCESSORS[demanda] = modulo
    return PROCESSORS[demanda]


def processar_evidencia(demanda: str, evidencia_id: str, sink: ResultSink) -> dict:
    mensagem = referencia.carregar_mensagem(demanda, evidencia_id)
    return _processor(demanda).processar(mensagem, sink)


def processar_lote(demanda: str, sink: ResultSink) -> list[dict]:
    return _processor(demanda).processar_lote(sink)


def processar_instrucoes(caminho_json: str, sink: ResultSink) -> list[dict]:
    """
    Lê um arquivo de instruções manuais e processa só os itens listados.
    Cada item vira a "mensagem": demanda identifica a demanda, e a evidência é
    identificada por "numero_proposta" (nas amostras, é o próprio nome dos
    arquivos da evidência). Qualquer outra chave é o gabarito (referência) —
    inclusive numero_proposta, que também é validado como campo flexível
    pelas regras do DN001. Os arquivos são descobertos automaticamente pela
    convenção de nome na pasta da demanda.
    """
    itens = json.loads(Path(caminho_json).read_text(encoding="utf-8"))
    resultados = []
    for item in itens:
        demanda = item["demanda"]
        evidencia_id = item["numero_proposta"]
        gabarito = {k: v for k, v in item.items() if k != "demanda"}
        try:
            mensagem = {
                "demanda": demanda,
                "evidencia_id": evidencia_id,
                "referencia": gabarito or None,
                "arquivos": referencia.descobrir_arquivos(demanda, evidencia_id),
            }
            resultados.append(_processor(demanda).processar(mensagem, sink))
        except Exception as e:
            logger.error(f"{demanda} — erro em {evidencia_id}: {e}")
    return resultados


def run(args: list[str]) -> None:
    sink = TxtSink()

    if args and args[0] == "--instrucoes":
        caminho = args[1] if len(args) > 1 else "instrucoes.json"
        logger.info(f"Processando instruções de: {caminho}")
        resultados = processar_instrucoes(caminho, sink)
    elif len(args) >= 2:
        demanda, evidencia_id = args[0], args[1]
        logger.info(f"Processando evidência única: {demanda}/{evidencia_id}")
        resultados = [processar_evidencia(demanda, evidencia_id, sink)]
    elif args:
        demanda = args[0]
        logger.info(f"Processando lote completo: {demanda}")
        resultados = processar_lote(demanda, sink)
    else:
        raise SystemExit(
            "Uso: python -m app.worker.main <DN001|DN002|DN005> [evidencia_id] "
            "| --instrucoes <arquivo.json>"
        )

    logger.info(f"Concluído: {len(resultados)} evidência(s) processada(s)")


if __name__ == "__main__":
    run(sys.argv[1:])
