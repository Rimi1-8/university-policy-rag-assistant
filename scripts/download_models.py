"""Download the models into this project; reruns resume cached downloads."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from policy_assistant.environment import configure_environment
configure_environment(ROOT)

def download_huggingface_models():
    from huggingface_hub import snapshot_download
    allowed = ["config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json",
               "vocab.txt", "vocab.json", "merges.txt", "modules.json",
               "sentence_bert_config.json", "config_sentence_transformers.json",
               "model.safetensors", "1_Pooling/config.json", "README.md"]
    print("Downloading the local embedding model...", flush=True)
    snapshot_download("sentence-transformers/all-MiniLM-L6-v2",
                      local_dir=ROOT / "models/embeddings/all-MiniLM-L6-v2", allow_patterns=allowed)
    print("Downloading the Qwen tokenizer...", flush=True)
    snapshot_download("Qwen/Qwen3-1.7B", local_dir=ROOT / "models/tokenizers/qwen3",
                      allow_patterns=[name for name in allowed if name not in ("model.safetensors", "modules.json", "1_Pooling/config.json")])

def download_qwen():
    import httpx
    from manage import start_ollama
    from policy_assistant.config import get_settings
    start_ollama()
    settings = get_settings()
    print("Downloading", settings.model, "into", ROOT / "models/ollama", flush=True)
    last = {}
    with httpx.stream("POST", settings.ollama_url + "/api/pull",
                      json={"model": settings.model, "stream": True},
                      timeout=httpx.Timeout(900, connect=10), trust_env=False) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line:
                continue
            event = json.loads(line)
            if "error" in event:
                raise RuntimeError(event["error"])
            status, digest = event.get("status", ""), event.get("digest", "")
            completed = event.get("completed", 0) // (64 * 1024 * 1024)
            key = (status, digest)
            if last.get(key) != completed:
                last[key] = completed
                print(status, f'{event.get("completed", 0):,}/{event.get("total", 0):,}', flush=True)
    print("Qwen downloaded.", flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--embeddings-only", action="store_true")
    options = parser.parse_args()
    from policy_assistant.ocr import prepare_ocr_models
    prepare_ocr_models(ROOT)
    download_huggingface_models()
    if not options.embeddings_only:
        download_qwen()
