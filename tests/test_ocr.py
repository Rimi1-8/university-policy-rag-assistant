"""Regression checks for image-only PDFs, mixed PDFs, and OCR table rows."""
from io import BytesIO
import json
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
from policy_assistant.config import Settings
from policy_assistant.embeddings import embedding_tokenizer
from policy_assistant.ingestion import extract_chunks
from policy_assistant.ocr import format_ocr_rows
from policy_assistant.schemas import Upload
from tests.pdf_factory import make_pdf, SAMPLE_PAGES

def scanned_pdf():
    image = Image.new("RGB", (1500, 700), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=40)
    for index, line in enumerate([
        "ATTENDANCE POLICY",
        "Minimum attendance is 75 percent.",
        "Medical exemptions need written approval.",
    ]):
        draw.text((80, 100 + index * 110), line, fill="black", font=font)
    stream = BytesIO()
    image.save(stream, format="PDF", resolution=150)
    image.close()
    return stream.getvalue()

def test_image_only_pdf_is_read_with_real_local_ocr():
    content = scanned_pdf()
    assert not PdfReader(BytesIO(content)).pages[0].extract_text()
    settings = Settings()
    documents, count = extract_chunks(
        Upload("scan.pdf", content), embedding_tokenizer(str(settings.embedding_path)), settings
    )
    assert count == 1
    assert any("75" in document.page_content for document in documents)
    assert all(document.metadata["extraction_method"] == "ocr" for document in documents)
    assert all(json.loads(document.metadata["pages"]) == [1] for document in documents)

def test_mixed_scanned_and_selectable_pages_keep_original_page_numbers():
    writer = PdfWriter()
    writer.append(PdfReader(BytesIO(scanned_pdf())))
    writer.append(PdfReader(BytesIO(make_pdf([SAMPLE_PAGES[1]]))))
    stream = BytesIO()
    writer.write(stream)
    settings = Settings()
    documents, count = extract_chunks(
        Upload("mixed.pdf", stream.getvalue()), embedding_tokenizer(str(settings.embedding_path)), settings
    )
    assert count == 2
    scanned = next(document for document in documents if "75" in document.page_content)
    digital = next(document for document in documents if "10 working days" in document.page_content)
    assert json.loads(scanned.metadata["ocr_pages"]) == [1]
    assert json.loads(digital.metadata["pages"]) == [2]
    assert digital.metadata["extraction_method"] == "text"

def test_selectable_text_does_not_invoke_ocr(monkeypatch):
    def should_not_run(*args):
        raise AssertionError("Native text must use the fast path.")
    monkeypatch.setattr("policy_assistant.ingestion.ScannedPageReader.read", should_not_run)
    settings = Settings()
    documents, _ = extract_chunks(
        Upload("digital.pdf", make_pdf(SAMPLE_PAGES)),
        embedding_tokenizer(str(settings.embedding_path)), settings
    )
    assert all(document.metadata["extraction_method"] == "text" for document in documents)

def test_ocr_rows_keep_fee_labels_and_values_together():
    def box(x, y):
        return [[x, y], [x + 70, y], [x + 70, y + 20], [x, y + 20]]
    result = format_ocr_rows([
        [box(200, 12), "1000", 0.99], [box(10, 10), "Tuition", 0.99],
        [box(200, 70), "200", 0.99], [box(10, 72), "Library", 0.99],
        [box(10, 130), "unreadable", 0.1],
    ])
    assert result == "Tuition | 1000\nLibrary | 200"
