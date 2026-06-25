"""
Saída do resultado da auditoria. Hoje só existe TxtSink (grava .txt local).

Evolução futura: QueueSink (devolve o resultado para uma fila) e ApiSink
(POST em uma API) vão implementar a mesma interface ResultSink, sem exigir
mudanças nos processors — eles só recebem um `sink: ResultSink` e chamam
`sink.enviar(...)`.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from loguru import logger

from app.core.config import settings


class ResultSink(ABC):
    @abstractmethod
    def enviar(self, demanda: str, evidencia_id: str, resultado: dict) -> None:
        """Recebe o resultado de calcular_resultado() e o persiste/envia."""


class TxtSink(ResultSink):
    """Grava um .txt legível em settings.pasta_saida."""

    def __init__(self, pasta_saida: str | None = None):
        self.pasta_saida = Path(pasta_saida or settings.pasta_saida)
        self.pasta_saida.mkdir(parents=True, exist_ok=True)

    def enviar(self, demanda: str, evidencia_id: str, resultado: dict) -> None:
        caminho = self.pasta_saida / f"{demanda}_{evidencia_id}.txt"
        caminho.write_text(self._formatar(demanda, evidencia_id, resultado), encoding="utf-8")
        logger.success(f"Resultado gravado: {caminho}")

    @staticmethod
    def _formatar(demanda: str, evidencia_id: str, resultado: dict) -> str:
        linhas = [
            f"Demanda:       {demanda}",
            f"Evidência:     {evidencia_id}",
            f"Processado em: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
            f"Status:        {resultado['status'].upper()}",
            f"Acurácia:      {resultado['acuracia']:.2%}",
            "",
            "Campos:",
        ]
        for campo, info in resultado.get("campos", {}).items():
            linhas.append(
                f"  - {campo} [{info['tipo']}] "
                f"extraído={info['extraido']!r} referência={info['referencia']!r} "
                f"score={info['score']}"
            )
        return "\n".join(linhas) + "\n"
