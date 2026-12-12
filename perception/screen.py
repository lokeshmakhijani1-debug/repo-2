"""Local desktop screenshot capture."""
from io import BytesIO
from PIL import Image
import mss
from config import SCREEN_MONITOR, SCREEN_MAX_EDGE

def capture_screen() -> tuple[Image.Image, int, int]:
    with mss.mss() as sct:
        monitors = sct.monitors
        index = SCREEN_MONITOR if 0 < SCREEN_MONITOR < len(monitors) else 1
        shot = sct.grab(monitors[index])
        image = Image.frombytes("RGB", shot.size, shot.rgb)
    width, height = image.size
    scale = min(1.0, SCREEN_MAX_EDGE / max(width, height))
    if scale < 1.0:
        image = image.resize((int(width * scale), int(height * scale)))
    return image, width, height

def image_to_png_bytes(image: Image.Image) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
