"""Optional OCR. Failure is non-fatal; visual perception can still proceed."""
import shutil
import pytesseract
from config import TESSERACT_CMD, OCR_LANGUAGE

def read_screen_text(image) -> str:
    if TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
    elif not shutil.which("tesseract"):
        return "[OCR unavailable: install Tesseract or set TESSERACT_CMD]"
    try:
        text = pytesseract.image_to_string(image, lang=OCR_LANGUAGE)
        return text.strip()[:12000] or "[No readable text detected]"
    except Exception as exc:
        return f"[OCR error: {type(exc).__name__}: {exc}]"
