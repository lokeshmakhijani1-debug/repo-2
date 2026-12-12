# Ollama Desktop Chat Prototype

A standalone Windows laptop screen-observation and GUI-control prototype. It uses a terminal chat loop, local Ollama, screenshots, optional OCR, and a guarded desktop-action executor. It is not part of Remote Desk Pro.

## Safety defaults
- Dry-run is ON by default: actions are previewed, never executed.
- Live mode still asks for confirmation before every action.
- Only click, double-click, type, hotkey, scroll, wait, and done are supported.
- Dangerous/system hotkeys and out-of-screen coordinates are rejected.
- No shell, PowerShell, process-launch, file-delete, or arbitrary-code action exists.

## Quick start (Windows 10, Python 3.12)
```powershell
git clone https://github.com/lokeshmakhijani1-debug/repo-2.git
cd repo-2
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m app
```

Check Ollama first:
```powershell
ollama list
ollama run llama3.2:3b
```
In another terminal, make sure the Ollama API responds at http://localhost:11434. Configure `OLLAMA_TEXT_MODEL` and `OLLAMA_VISION_MODEL` in `.env`. Example models: `llama3.2:3b` and `moondream:latest`. Ollama model storage may be configured at `E:\\OllamaModels`; this app does not move or manage model files.

## First safe test
Start with the default dry-run. Type: `What is visible on my screen?` then `Describe the open window`. The app captures the screen and asks Ollama for a plan; action proposals are displayed but not executed. To test live execution, set `DRY_RUN=false` in `.env`; each action still requires typing `yes` at the confirmation prompt. Start with a harmless click in an empty area.

## Chat commands
- `/screen` capture and describe the current screen
- `/dry-run on|off` change dry-run for this session
- `/help` show commands
- `/quit` exit

## Layout
- `app.py`: terminal chat loop and orchestration
- `config.py`: environment-backed settings
- `perception/screen.py`: screenshot capture
- `perception/ocr.py`: optional Tesseract OCR
- `perception/ollama.py`: local Ollama chat/vision API
- `agent/planner.py`: constrained action planning
- `control/guard.py`: policy and coordinate validation
- `control/executor.py`: PyAutoGUI execution (with optional Pywinauto availability check)

## Notes
Python dependencies are deliberately light. Pywinauto is optional and can be used later for reliable Windows UI Automation targeting; the first prototype uses PyAutoGUI coordinates. OCR requires a local Tesseract installation. If it is not on PATH, set `TESSERACT_CMD` to its executable path. No screenshots are uploaded to any hosted service: the Ollama requests go to the configured local endpoint.
