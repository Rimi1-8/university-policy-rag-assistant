"""Extract the portable Ollama executable and CPU runtime only."""
from pathlib import Path
import shutil
import sys
import zipfile

root = Path(__file__).resolve().parents[1]
target = (root / "runtime/ollama").resolve()
with zipfile.ZipFile(sys.argv[1]) as archive:
    selected = []
    for info in archive.infolist():
        name = info.filename.replace("\\", "/")
        lower = name.lower()
        # GPU bundles are unnecessary on this CPU-only machine.
        if any(token in lower for token in ("cuda", "rocm", "vulkan", "mlx", "cublas", "cudart", "nvrtc", "nvidia")):
            continue
        destination = (target / name).resolve()
        if not destination.is_relative_to(target):
            raise ValueError("Unsafe path in Ollama archive")
        if info.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, destination.open("wb") as output:
                shutil.copyfileobj(source, output)
            selected.append(name)
    print("Extracted portable CPU files:", len(selected))
    print("\n".join(selected[:30]))
if not (target / "ollama.exe").is_file():
    raise RuntimeError("Ollama executable not found in archive")
