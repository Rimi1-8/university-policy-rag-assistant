from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_minimal_ui_starts_without_documents_or_model_calls():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=60)
    assert not app.exception
    assert app.title[0].value == "University Policy Assistant"
    assert app.text_area[0].label == "Your question"
    assert app.button[0].label == "Ask"
    assert app.button[0].disabled


def test_scanned_pdf_upload_is_processed_in_the_interface():
    from types import SimpleNamespace
    from unittest.mock import patch
    from tests.test_ocr import scanned_pdf
    content = scanned_pdf()
    upload = SimpleNamespace(name="scan.pdf", getvalue=lambda: content)
    with patch("streamlit.file_uploader", return_value=[upload]):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=120)
    assert not app.exception
    assert not app.button[0].disabled
    assert app.session_state.corpus.files == 1
    assert app.session_state.corpus.chunks > 0
