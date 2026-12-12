"""Small synchronous client for the local Ollama HTTP API."""
import base64
import requests
from config import (OLLAMA_BASE_URL, OLLAMA_TEXT_MODEL, OLLAMA_VISION_MODEL,
                    USE_VISION_MODEL, REQUEST_TIMEOUT_SECONDS)

class OllamaError(RuntimeError):
    pass

def _chat(model: str, prompt: str, image_bytes: bytes | None = None) -> str:
    payload = {"model": model, "stream": False,
               "messages": [{"role": "user", "content": prompt}]}
    if image_bytes:
        payload["messages"][0]["images"] = [base64.b64encode(image_bytes).decode("ascii")]
    try:
        response = requests.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload,
                                 timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        data = response.json()
        return data.get("message", {}).get("content", "").strip()
    except requests.RequestException as exc:
        raise OllamaError(f"Cannot reach Ollama at {OLLAMA_BASE_URL}: {exc}") from exc
    except (ValueError, KeyError) as exc:
        raise OllamaError(f"Unexpected Ollama response: {exc}") from exc

def describe_screen(prompt: str, image_bytes: bytes, ocr_text: str) -> str:
    context = f"{prompt}\n\nOCR text (may be incomplete):\n{ocr_text}"
    if USE_VISION_MODEL:
        try:
            return _chat(OLLAMA_VISION_MODEL, context, image_bytes)
        except OllamaError as exc:
            print(f"[WARN] Vision model unavailable; falling back to text model: {exc}")
    return _chat(OLLAMA_TEXT_MODEL,
                 context + "\n\nImage analysis is unavailable. Use only the OCR evidence; say when uncertain.")

def plan_action(prompt: str, screen_summary: str, ocr_text: str) -> str:
    system_prompt = (
        "You are a cautious Windows desktop assistant. Return exactly one JSON object, "
        "no markdown, with keys action, reason and args. action must be one of "
        "click,double_click,type,hotkey,scroll,wait,done. "
        "Allowed args: click/double_click {x,y}; type {text}; hotkey {keys:[...]}; "
        "scroll {amount,x,y}; wait {seconds}; done {}. "
        "Use physical screen pixel coordinates, not resized-image coordinates. "
        "If coordinates or intent are uncertain, choose done. Never request shell commands, "
        "passwords, destructive actions, security changes, or bypasses. "
        "Never invent coordinates: base them on the visual description and OCR. "
        "One action only. The human will review it."
    )
    prompt_text = (f"{system_prompt}\n\nUser request: {prompt}\n"
                   f"Screen analysis: {screen_summary}\nOCR: {ocr_text[:5000]}\n"
                   "Return one JSON object.")
    return _chat(OLLAMA_TEXT_MODEL, prompt_text)
