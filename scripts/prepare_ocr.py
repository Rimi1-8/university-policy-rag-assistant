"""Install the packaged OCR weights into the project's model directory."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from policy_assistant.environment import configure_environment
configure_environment(ROOT)
from policy_assistant.ocr import prepare_ocr_models

if __name__ == "__main__":
    print("Local OCR models:", prepare_ocr_models(ROOT))
