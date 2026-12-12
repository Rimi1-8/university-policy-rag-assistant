"""Record the tested dependency versions and a Windows reproducibility lock."""
from importlib.metadata import version
from pathlib import Path
import re
import subprocess
import sys
ROOT = Path(__file__).resolve().parents[1]
names = [re.split(r"[<>=!~\[]", line)[0] for line in (ROOT / "requirements.in").read_text().splitlines()
         if line and not line.startswith("#")]
(ROOT / "requirements.txt").write_text(
    "# Tested direct dependencies; install CPU PyTorch first.\n" +
    "\n".join(f"{name}=={version(name)}" for name in names) + "\n", encoding="utf-8"
)
frozen = subprocess.check_output([sys.executable, "-m", "pip", "freeze"], text=True)
(ROOT / "requirements.lock.windows.txt").write_text(
    "--extra-index-url https://download.pytorch.org/whl/cpu\n" + frozen, encoding="utf-8"
)
print("Recorded tested versions in requirements.txt and requirements.lock.windows.txt.")
