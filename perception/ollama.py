"""Small synchronous client for the local Ollama HTTP API."""
import base64
import logging
import time
import requests
from config import (OLLAMA_BASE_URL, OLLAMA_TEXT_MODEL, OLLAMA_VISION_MODEL,
                    USE_VISION_MODEL, REQUEST_TIMEOUT_SECONDS, OLLAMA_TEXT_TIMEOUT_SECONDS, OLLAMA_VISION_TIMEOUT_SECONDS, OLLAMA_MAX_RETRIES, OLLAMA_RETRY_BACKOFF_SECONDS)

class OllamaError(RuntimeError):
    pass


logger = logging.getLogger(__name__)

def _post_with_retry(url, payload, timeout, model):
    last_error = None
    for attempt in range(OLLAMA_MAX_RETRIES + 1):
        started = time.monotonic()
        try:
            response = requests.post(url, json=payload, timeout=timeout)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise OllamaError("Ollama response must be a JSON object.")
            logger.info("ollama model=%s latency=%.2fs retries=%d", model, time.monotonic()-started, attempt)
            return data
        except requests.Timeout as exc:
            last_error, reason = exc, "timeout"
        except requests.ConnectionError as exc:
            last_error, reason = exc, "connection"
        except requests.HTTPError as exc:
            last_error = exc
            reason = f"http_{exc.response.status_code if exc.response is not None else 'error'}"
            if exc.response is not None and 400 <= exc.response.status_code < 500:
                break
        except requests.RequestException as exc:
            last_error, reason = exc, "request"
        except (ValueError, OllamaError) as exc:
            last_error, reason = exc, "malformed_response"
            break
        logger.warning("ollama model=%s attempt=%d/%d reason=%s error=%s", model, attempt+1, OLLAMA_MAX_RETRIES+1, reason, last_error)
        if attempt < OLLAMA_MAX_RETRIES:
            time.sleep(OLLAMA_RETRY_BACKOFF_SECONDS * (attempt+1))
    raise OllamaError(f"Ollama request failed for {model} after {attempt+1} attempt(s): {last_error}") from last_error


def _chat(model: str, prompt: str, image_bytes: bytes | None = None) -> str:
    payload = {"model": model, "stream": False, "messages": [{"role": "user", "content": prompt}]}
    if image_bytes:
        payload["messages"][0]["images"] = [base64.b64encode(image_bytes).decode("ascii")]
    data = _post_with_retry(f"{OLLAMA_BASE_URL}/api/chat", payload, OLLAMA_TEXT_TIMEOUT_SECONDS, model)
    message = data.get("message")
    output = message.get("content", "").strip() if isinstance(message, dict) else ""
    if not output:
        raise OllamaError(f"Text model {model} returned an empty or malformed response.")
    return output


def _vision_generate(prompt: str, image_bytes: bytes) -> str:
    payload = {"model": OLLAMA_VISION_MODEL, "prompt": prompt,
               "images": [base64.b64encode(image_bytes).decode("ascii")],
               "stream": False, "keep_alive": "15m", "options": {"num_predict": 128}}
    data = _post_with_retry(f"{OLLAMA_BASE_URL}/api/generate", payload,
                            OLLAMA_VISION_TIMEOUT_SECONDS, OLLAMA_VISION_MODEL)
    output = data.get("response", "")
    if not isinstance(output, str) or not output.strip():
        message = data.get("message")
        output = message.get("content", "") if isinstance(message, dict) else ""
    if not isinstance(output, str) or not output.strip():
        raise OllamaError(f"Vision model {OLLAMA_VISION_MODEL} returned an empty or malformed response.")
    return output.strip()


def describe_screen(prompt: str, image_bytes: bytes, ocr_text: str) -> str:
    context = f"{prompt}\n\nOCR text (may be incomplete):\n{ocr_text}"
    if USE_VISION_MODEL:
        try:
            return _vision_generate(context, image_bytes)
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
