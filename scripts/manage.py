"""Start/stop only this project's background services, without global installation."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import time
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from policy_assistant.environment import configure_environment
configure_environment(ROOT)
from policy_assistant.config import get_settings

STATE = ROOT / "runtime/processes.json"

def _state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}

def _record(name, process):
    import psutil
    state = _state()
    state[name] = {"pid": process.pid, "created": psutil.Process(process.pid).create_time()}
    STATE.write_text(json.dumps(state, indent=2))

def _healthy(url):
    import httpx
    try:
        return httpx.get(url, timeout=2, trust_env=False).status_code == 200
    except httpx.HTTPError:
        return False

def _launch(name, arguments, extra_env=None):
    env = os.environ.copy()
    # These overrides apply only to project child processes, never to Windows settings.
    env.update({
        "USERPROFILE": str(ROOT / "runtime/home"),
        "APPDATA": str(ROOT / "runtime/home/AppData/Roaming"),
        "LOCALAPPDATA": str(ROOT / "runtime/home/AppData/Local"),
        "OLLAMA_MODELS": str(ROOT / "models/ollama"),
        "OLLAMA_NO_CLOUD": "1", "OLLAMA_NOHISTORY": "1",
        "OLLAMA_NUM_PARALLEL": "1", "OLLAMA_MAX_LOADED_MODELS": "1",
        "OLLAMA_CONTEXT_LENGTH": "2048", "OLLAMA_VULKAN": "0",
        "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
    })
    env.update(extra_env or {})
    for directory in ("runtime/logs", "runtime/home", "runtime/home/AppData/Roaming", "runtime/home/AppData/Local"):
        (ROOT / directory).mkdir(parents=True, exist_ok=True)
    with (ROOT / f"runtime/logs/{name}.log").open("ab") as log:
        process = subprocess.Popen(
            arguments, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    _record(name, process)
    return process

def start_ollama():
    settings = get_settings()
    if _healthy(settings.ollama_url + "/api/tags"):
        return
    binary = ROOT / "runtime/ollama/ollama.exe"
    if not binary.exists():
        raise RuntimeError("Portable Ollama is missing. Run scripts/setup.ps1.")
    endpoint = urlparse(settings.ollama_url)
    process = _launch("ollama", [str(binary), "serve"], {"OLLAMA_HOST": endpoint.netloc})
    for _ in range(60):
        if _healthy(settings.ollama_url + "/api/tags"):
            print("Local Ollama ready:", settings.ollama_url, flush=True)
            return
        if process.poll() is not None:
            break
        time.sleep(0.5)
    raise RuntimeError("Ollama did not start. See runtime/logs/ollama.log.")

def start_app():
    start_ollama()
    if _healthy("http://127.0.0.1:8501/_stcore/health"):
        print("App already available: http://127.0.0.1:8501")
        return
    process = _launch("streamlit", [
        sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
        "--server.address=127.0.0.1", "--server.port=8501", "--server.headless=true",
    ])
    for _ in range(60):
        if _healthy("http://127.0.0.1:8501/_stcore/health"):
            print("Open http://127.0.0.1:8501")
            return
        if process.poll() is not None:
            break
        time.sleep(0.5)
    raise RuntimeError("Streamlit did not start. See runtime/logs/streamlit.log.")

def stop():
    import psutil
    state = _state()
    for name in ("streamlit", "ollama"):
        info = state.get(name)
        if not info:
            continue
        try:
            process = psutil.Process(info["pid"])
            # Refuse to stop an unrelated process after a PID has been reused.
            if abs(process.create_time() - info["created"]) > 0.1:
                continue
            command = " ".join(process.cmdline()).lower()
            if str(ROOT).lower() not in command:
                continue
            children = process.children(recursive=True)
            for child in reversed(children):
                child.terminate()
            process.terminate()
            psutil.wait_procs([process, *children], timeout=10)
            print("Stopped", name)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    STATE.write_text("{}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["start", "ollama", "stop"])
    action = parser.parse_args().action
    try:
        {"start": start_app, "ollama": start_ollama, "stop": stop}[action]()
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
