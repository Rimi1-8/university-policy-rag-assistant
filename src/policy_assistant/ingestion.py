"""PDF ingestion with section context, table preservation, and page provenance."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import PureWindowsPath
import re
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from .config import Settings
from .fee_tables import compact, extract_fee_schedules, fee_documents, page_programmes
from .ocr import ScannedPageReader
from .schemas import AssistantError, Upload

INGESTION_VERSION = 3

def safe_filename(name: str) -> str:
    return re.sub(r"[\x00-\x1f]", "", PureWindowsPath(name).name)[:120] or "document.pdf"

def is_heading(line: str) -> bool:
    text = line.strip()
    if not 3 <= len(text) <= 90 or "|" in text or text.endswith((".", ";", ",", "?")):
        return False
    if re.match(r"^(?:\d+(?:\.\d+)*[.)]?\s+)[A-Z]", text):
        return True
    words = re.findall(r"[A-Za-z]+", text)
    return bool(words) and (text.isupper() or (
        len(words) <= 9 and sum(word[0].isupper() for word in words) / len(words) >= 0.8
    ))

def extract_chunks(upload: Upload, tokenizer, settings: Settings, policy_metadata=None, on_progress=None):
    filename = safe_filename(upload.filename)
    if not filename.lower().endswith(".pdf") or not upload.content.lstrip().startswith(b"%PDF-"):
        raise AssistantError(f"{filename}: please upload a valid PDF.")
    digest = sha256(upload.content).hexdigest()
    ocr_reader, ocr_pages, table_documents, page_scopes = None, set(), [], {}
    metadata = policy_metadata or {}
    try:
        reader = PdfReader(BytesIO(upload.content))
        if reader.is_encrypted:
            raise AssistantError(f"{filename}: password-protected PDFs are not supported.")
        if len(reader.pages) > settings.max_pages:
            raise AssistantError(f"{filename}: maximum {settings.max_pages} pages per PDF.")
        labels = reader.page_labels
        sections = []
        title, blocks, characters = "General", [], 0
        def flush():
            nonlocal blocks
            if blocks:
                sections.append((title, blocks))
                blocks = []
        for page_number, page in enumerate(reader.pages, start=1):
            try:
                text = (page.extract_text() or "").replace("\x00", "").strip()
            except Exception:
                if not settings.ocr_enabled:
                    raise
                text = ""
            needs_ocr = (settings.ocr_enabled
                         and sum(c.isalnum() for c in text) < settings.ocr_min_native_chars
                         and page.get_contents() is not None)
            if on_progress:
                on_progress(filename, page_number, len(reader.pages), "ocr" if needs_ocr else "text")
            regions = None
            if needs_ocr:
                if ocr_reader is None:
                    ocr_reader = ScannedPageReader(upload.content, settings)
                try:
                    recognized = ocr_reader.read(page_number - 1)
                    regions = ocr_reader.last_regions
                except AssistantError:
                    raise
                except Exception as exc:
                    raise AssistantError(f"{filename}: OCR could not read page {page_number}.") from exc
                if len(recognized.strip()) > len(text):
                    text = recognized.strip()
                    ocr_pages.add(page_number)
            dense_text = compact(text)
            fee_page = all(word in dense_text for word in ("semester", "tuition", "total"))
            if fee_page and regions is None and settings.ocr_enabled:
                if ocr_reader is None:
                    ocr_reader = ScannedPageReader(upload.content, settings)
                regions = ocr_reader.read_regions(page_number - 1)
            schedules = extract_fee_schedules(regions) if regions else []
            if schedules:
                page_scopes[page_number] = schedules[0]
                table_documents.extend(fee_documents(schedules, filename, digest, page_number, labels[page_number - 1]))
            characters += len(text)
            if characters > 1_500_000:
                raise AssistantError(f"{filename}: extracted document text is too large.")
            if fee_page:
                # A fee grid is one page section, not dozens of unrelated row headings.
                flush()
                if schedules:
                    context = schedules[0]
                    fee_title = f"{'/'.join(context['programmes'])}; {context['funding']}; academic year {context['academic_year']}"
                else:
                    header = next((line for line in text.splitlines()
                                   if "feestructure" in compact(line)), "Fee schedule")
                    fee_title = header
                sections.append((fee_title[:90], [(page_number, text)]))
                title = "General"
                continue
            buffer = []
            for line in text.splitlines():
                if is_heading(line):
                    if buffer:
                        blocks.append((page_number, "\n".join(buffer)))
                        buffer = []
                    flush()
                    title = line.strip()
                buffer.append(line)
            if buffer:
                blocks.append((page_number, "\n".join(buffer)))
        flush()
    except AssistantError:
        raise
    except Exception as exc:
        raise AssistantError(f"{filename}: the PDF could not be read.") from exc
    finally:
        if ocr_reader is not None:
            ocr_reader.close()
    if not sections or sum(len(block[1].strip()) for _, parts in sections for block in parts) < 20:
        raise AssistantError(f"{filename}: no readable text found, even after OCR. Try a clearer scan.")

    documents = []
    for section_number, (section, parts) in enumerate(sections):
        prefix = f"Section: {section[:90]}\n"
        prefix_tokens = len(tokenizer.encode(prefix, add_special_tokens=True))
        chunk_size = max(16, min(settings.chunk_tokens, 248 - prefix_tokens))
        splitter = RecursiveCharacterTextSplitter.from_huggingface_tokenizer(
            tokenizer, chunk_size=chunk_size, chunk_overlap=min(settings.chunk_overlap, chunk_size // 4),
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        text, spans = "", []
        for page_number, block in parts:
            if text:
                text += "\n\n"
            start = len(text)
            text += block
            spans.append((start, len(text), page_number))
        cursor = 0
        for chunk in splitter.split_text(text):
            position = text.find(chunk, cursor)
            if position < 0:
                pages = sorted({page for _, _, page in spans})
            else:
                pages = sorted({page for start, end, page in spans
                                if start < position + len(chunk) and end > position})
                cursor = position + 1
            content = prefix + chunk
            if len(tokenizer.encode(content, add_special_tokens=True)) > 256:
                raise AssistantError("Passage exceeds the embedding limit. Reduce RAG_CHUNK_TOKENS.")
            scope = page_scopes.get(pages[0], {}) if len(pages) == 1 else {}
            programme = metadata.get("programme") or (scope.get("programmes") or ["ALL"])[0]
            year = metadata.get("academic_year") or scope.get("academic_year") or "ALL"
            chunk_id = sha256(f"{digest}:{filename}:{section_number}:{len(documents)}:{chunk}".encode()).hexdigest()
            documents.append(Document(page_content=content, id=chunk_id, metadata={
                "chunk_id": chunk_id, "document_id": digest, "filename": filename,
                "section": section[:90], "page_start": min(pages), "page_end": max(pages),
                "pages": json.dumps(pages), "page_labels": json.dumps([str(labels[p - 1]) for p in pages]),
                "ocr_pages": json.dumps([page for page in pages if page in ocr_pages]),
                "extraction_method": "ocr" if all(p in ocr_pages for p in pages) else "mixed" if any(p in ocr_pages for p in pages) else "text",
                "programme": str(programme)[:80], "academic_year": str(year)[:40], "document_type": "passage",
            }))
    for document in table_documents:
        if len(tokenizer.encode(document.page_content)) > 256:
            raise AssistantError("A fee summary exceeded the embedding limit.")
    documents.extend(table_documents)
    if not documents:
        raise AssistantError(f"{filename}: no usable passages were extracted.")
    return documents, len(reader.pages)
