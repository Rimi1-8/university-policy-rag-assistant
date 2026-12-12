"""Validate portable paths, runtime assets, and deployment configuration."""
from pathlib import Path
import json
import sys
import tomllib
import yaml

ROOT = Path(__file__).resolve().parents[1]
assert Path(sys.base_prefix).resolve().is_relative_to(ROOT), sys.base_prefix
required = [
    "runtime/python/python.exe", "runtime/ollama/ollama.exe",
    "models/embeddings/all-MiniLM-L6-v2/model.safetensors",
    "models/tokenizers/qwen3/tokenizer.json",
    "models/ocr/ch_PP-OCRv4_det_infer.onnx",
    "models/ocr/ch_PP-OCRv4_rec_infer.onnx",
    "models/ocr/ch_ppocr_mobile_v2.0_cls_infer.onnx",
    "models/ollama/manifests/registry.ollama.ai/library/qwen3/1.7b",
    "requirements.txt", "requirements.lock.windows.txt", "Start.bat", "Stop.bat",
    "Dockerfile", "compose.yaml",
]
for name in required:
    assert (ROOT / name).is_file(), f"Missing: {name}"
compose = yaml.safe_load((ROOT / "compose.yaml").read_text())
assert set(compose["services"]) == {"ollama", "app"}
assert compose["services"]["app"]["depends_on"]["ollama"]["condition"] == "service_healthy"
assert compose["services"]["app"]["ports"] == ["127.0.0.1:8501:8501"]
tomllib.loads((ROOT / ".streamlit/config.toml").read_text())
print("Portable paths, required assets, Streamlit config, and Compose structure verified.")
report = {"root": str(ROOT), "python_runtime": sys.base_prefix,
          "required_assets": required, "compose_structure_valid": True,
          "docker_build_executed": False}
target = ROOT / "runtime/verification/bundle.json"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(report, indent=2), encoding="utf-8")
