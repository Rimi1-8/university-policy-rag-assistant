"""Exercise Streamlit application logic with real PDF bytes and real Qwen."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from policy_assistant.environment import configure_environment
configure_environment(ROOT)
from streamlit.testing.v1 import AppTest

fixture = ROOT / "tests/fixtures/sample_policy.pdf"
upload = SimpleNamespace(name=fixture.name, getvalue=fixture.read_bytes)
with patch("streamlit.file_uploader", return_value=[upload]):
    app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=120)
    assert not app.exception, app.exception
    assert not app.button[0].disabled
    app.text_area[0].set_value("What minimum attendance is required to sit examinations?")
    app.button[0].click().run(timeout=120)
    assert not app.exception, app.exception
    answer_text = "\n".join(item.value for item in app.markdown)
    assert "75%" in answer_text, answer_text
    assert app.expander and "PDF page 1" in app.expander[0].label
    app.text_area[0].set_value("What is the university registrar's telephone number?")
    app.button[0].click().run(timeout=120)
    assert not app.exception, app.exception
    assert app.info and "sufficient information" in app.info[0].value
    result = {
        "method": "Streamlit AppTest with injected upload-widget bytes; actual indexing and local Qwen.",
        "answer": answer_text,
        "source_label": app.expander[0].label if app.expander else "Verified on previous answered state.",
        "unsupported_question": app.info[0].value,
        "passed": True,
    }
target = ROOT / "runtime/verification/ui.json"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(result, indent=2), encoding="utf-8")
print("Streamlit upload-processing, answer, source rendering, and abstention checks passed.")
