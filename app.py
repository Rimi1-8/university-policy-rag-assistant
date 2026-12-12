"""Upload PDFs, ask a question, and read a source-grounded answer."""
from pathlib import Path
import hashlib
import logging
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from policy_assistant.environment import configure_environment
configure_environment(ROOT)

import streamlit as st
from policy_assistant.config import get_settings
from policy_assistant.schemas import AssistantError, Upload
from policy_assistant.service import AssistantService

logging.basicConfig(level=logging.INFO)
st.set_page_config(page_title="University Policy Assistant", page_icon="📄", layout="centered")
st.markdown("<style>.block-container{max-width:760px;padding-top:2.5rem}footer{visibility:hidden}</style>",
            unsafe_allow_html=True)
st.title("University Policy Assistant")
st.caption("Upload policy PDFs, then ask a question about them.")

@st.cache_resource
def get_service():
    return AssistantService(get_settings())

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid4())

files = st.file_uploader("Upload policy PDFs", type=["pdf"], accept_multiple_files=True)
service = get_service()
if files:
    uploads = [Upload(file.name, file.getvalue()) for file in files]
    fingerprint = hashlib.sha256(b"".join(
        file.filename.encode() + hashlib.sha256(file.content).digest() for file in uploads
    )).hexdigest()
    if st.session_state.get("fingerprint") != fingerprint:
        st.session_state.pop("answer", None)
        st.session_state.pop("corpus", None)
        st.session_state.pop("fee_context", None)
        progress_status = st.empty()
        def show_progress(filename, page, total, method):
            suffix = " · reading scanned text" if method == "ocr" else ""
            progress_status.caption(f"{filename}: page {page} of {total}{suffix}")
        try:
            with st.spinner("Preparing your documents…"):
                corpus = service.index(uploads, st.session_state.session_id, on_progress=show_progress)
            st.session_state.corpus = corpus
            st.session_state.fingerprint = fingerprint
        except AssistantError as exc:
            st.error(str(exc))
        except Exception:
            logging.exception("Document processing failed")
            st.error("The documents could not be processed. Check that they are readable PDFs.")
        finally:
            progress_status.empty()
    if "corpus" in st.session_state:
        count = st.session_state.corpus.files
        st.caption(f"{count} document{'s' if count != 1 else ''} ready.")
else:
    for key in ("corpus", "fingerprint", "answer", "fee_context"):
        st.session_state.pop(key, None)

with st.form("question_form", clear_on_submit=False):
    question = st.text_area("Your question", placeholder="What are the attendance requirements?",
                            height=110, max_chars=1200)
    submitted = st.form_submit_button("Ask", type="primary", disabled="corpus" not in st.session_state)
if submitted:
    st.session_state.pop("answer", None)
    try:
        with st.spinner("Reading the relevant policies…"):
            st.session_state.answer = service.ask(
                st.session_state.corpus, question, query_context=st.session_state.get("fee_context")
            )
            st.session_state.fee_context = st.session_state.answer.query_context
    except AssistantError as exc:
        st.error(str(exc))

if "answer" in st.session_state:
    result = st.session_state.answer
    st.markdown("**Answer**")
    if result.status in ("insufficient_evidence", "needs_clarification"):
        st.info(result.answer)
    else:
        st.write(result.answer)
    for source in result.sources:
        pages = ", ".join(str(page) for page in source.pages)
        with st.expander(f"[{source.source_id}] {source.filename} · PDF page {pages}"):
            st.caption(source.section)
            st.text(source.excerpt)
