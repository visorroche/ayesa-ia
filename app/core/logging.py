import sys
from pathlib import Path

from loguru import logger

Path("logs").mkdir(exist_ok=True)

logger.remove()
logger.add(sys.stdout, format="{time:HH:mm:ss} | {level} | {message}", level="INFO")
logger.add("logs/worker.log", rotation="10 MB", retention="7 days", level="DEBUG")
