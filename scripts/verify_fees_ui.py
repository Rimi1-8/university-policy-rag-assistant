"""Verify the real fee upload and clarification flow in the minimal Streamlit UI."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from policy_assistant.environment import configure_environment
configure_environment(ROOT)
from streamlit.testing.v1 import AppTest

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    options = parser.parse_args()
    upload = SimpleNamespace(name=options.pdf.name, getvalue=options.pdf.read_bytes)
    with patch("streamlit.file_uploader", return_value=[upload]):
        app = AppTest.from_file(str(ROOT / "app.py")).run(timeout=180)
        assert not app.exception, app.exception
        assert not app.error, app.error
        assert not app.button[0].disabled
        app.text_area[0].set_value("complete3rd semester fees")
        app.button[0].click().run(timeout=60)
        assert not app.exception, app.exception
        assert app.info and "programme" in app.info[0].value
        app.text_area[0].set_value("mtech, hosteller and i belong to st category")
        app.button[0].click().run(timeout=60)
        assert not app.exception, app.exception
        if app.session_state.answer.status == "needs_clarification":
            app.text_area[0].set_value("regular programme")
            app.button[0].click().run(timeout=60)
        assert not app.exception, app.exception
        result = app.session_state.answer
        assert result.status == "answered", result
        text = "\n".join(item.value for item in app.markdown)
        assert "32,450" in text and "34,220" in text and "23,190" in text, text
        assert app.expander and "PDF page 3" in app.expander[0].label
        app.text_area[0].set_value("single room")
        app.button[0].click().run(timeout=60)
        assert not app.exception, app.exception
        single = app.session_state.answer
        assert single.status == "answered" and "34,220" in single.answer
        assert "32,450" not in single.answer
        app.text_area[0].set_value("Complete fees including mess")
        app.button[0].click().run(timeout=60)
        assert not app.exception, app.exception
        assert app.session_state.answer.status == "insufficient_evidence"
        assert app.info and "mess" in app.info[0].value.lower()
        record = {
            "passed": True,
            "method": "Streamlit AppTest with actual supplied PDF bytes, cached local OCR, real indexing and fee service.",
            "initial_answer": result.model_dump(),
            "single_room_followup": single.model_dump(),
            "unsupported_mess_total": app.session_state.answer.model_dump(),
            "source_label": app.expander[0].label,
        }
    target = ROOT / "runtime/verification/fees/ui.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Real fee upload, scope clarification, room follow-up, citations, and missing-mess checks passed.")
