"""Environment-backed configuration."""
import os
from dotenv import load_dotenv

load_dotenv()

def _bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_TEXT_MODEL = os.getenv("OLLAMA_TEXT_MODEL", "llama3.2:3b")
OLLAMA_VISION_MODEL = os.getenv("OLLAMA_VISION_MODEL", "moondream:latest")
USE_VISION_MODEL = _bool("USE_VISION_MODEL", True)
REQUEST_TIMEOUT_SECONDS = int(os.getenv("REQUEST_TIMEOUT_SECONDS", "90"))
DEFAULT_DRY_RUN = _bool("DRY_RUN", True)
CONFIRM_EVERY_ACTION = _bool("CONFIRM_EVERY_ACTION", True)
SCREEN_MONITOR = int(os.getenv("SCREEN_MONITOR", "1"))
SCREEN_MAX_EDGE = int(os.getenv("SCREEN_MAX_EDGE", "1280"))
TESSERACT_CMD = os.getenv("TESSERACT_CMD", "").strip()
OCR_LANGUAGE = os.getenv("OCR_LANGUAGE", "eng")
MAX_ACTIONS_PER_TURN = max(1, min(3, int(os.getenv("MAX_ACTIONS_PER_TURN", "1"))))

OLLAMA_TEXT_TIMEOUT_SECONDS = max(1, int(os.getenv("OLLAMA_TEXT_TIMEOUT_SECONDS", str(REQUEST_TIMEOUT_SECONDS))))
OLLAMA_VISION_TIMEOUT_SECONDS = max(1, int(os.getenv("OLLAMA_VISION_TIMEOUT_SECONDS", "240")))
OLLAMA_MAX_RETRIES = max(0, min(3, int(os.getenv("OLLAMA_MAX_RETRIES", "2"))))
OLLAMA_RETRY_BACKOFF_SECONDS = max(0.0, min(5.0, float(os.getenv("OLLAMA_RETRY_BACKOFF_SECONDS", "0.5"))))
