"""Keep project caches, temporary files and model downloads under the project."""
from pathlib import Path
import os

def configure_environment(root: Path) -> None:
    paths = {
        "HF_HOME": root / "cache/huggingface",
        "HF_HUB_CACHE": root / "cache/huggingface/hub",
        "TORCH_HOME": root / "cache/torch",
        "XDG_CACHE_HOME": root / "cache",
        "PIP_CACHE_DIR": root / "cache/pip",
        "TEMP": root / "runtime/tmp",
        "TMP": root / "runtime/tmp",
        "TMPDIR": root / "runtime/tmp",
        "PYTHONPYCACHEPREFIX": root / "cache/pycache",
    }
    for key, path in paths.items():
        path.mkdir(parents=True, exist_ok=True)
        os.environ[key] = str(path)
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["ANONYMIZED_TELEMETRY"] = "False"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["DO_NOT_TRACK"] = "1"
    os.environ["RAGAS_DO_NOT_TRACK"] = "true"

    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    os.environ["OTEL_SDK_DISABLED"] = "true"
