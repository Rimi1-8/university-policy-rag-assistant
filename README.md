# University Policy and Academic Assistant

A local retrieval-augmented generation (RAG) application for asking questions about university policy PDFs. Upload documents, enter a question, and receive an evidence-grounded answer with PDF page citations.

Built with **Python, LangChain LCEL, Chroma, Sentence Transformers, Streamlit, Qwen, Ollama, RapidOCR, BM25, and Ragas**. The default model is **Qwen3 1.7B**, selected for a CPU-only computer with 8 GB RAM.

## What it does

- Reads selectable-text PDFs and scanned pages using offline OCR.
- Splits policy text into sections and token-aware passages with source-page metadata.
- Combines dense semantic search with BM25 keyword search using reciprocal-rank fusion.
- Supports programme and academic-year filtering through the service API.
- Generates answers with local Qwen and validates references against retrieved passages.
- Reports insufficient evidence when a supported answer cannot be established.
- Handles supported semester-fee tables through structured extraction and verified Python arithmetic.
- Offers a minimal interface: **upload PDFs → ask a question → read the answer and sources**.

## Quick start on Windows

### Requirements

- 64-bit Windows, PowerShell, Git, and internet access for initial setup.
- Several GB of free disk space for Python, dependencies, model weights, and runtime archives.
- The local configuration was tested on a CPU-only machine with 8 GB RAM. Initial OCR and model loading can take time.

### 1. Clone and configure

```powershell
git clone https://github.com/Rimi1-8/university-policy-rag-assistant.git
cd university-policy-rag-assistant
Copy-Item .env.example .env
```

### 2. Set up the local runtime

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

Setup downloads portable Python, creates `.venv`, installs the Windows dependency lock and CPU PyTorch, downloads portable Ollama and the local models, and starts the app. Rerun the command to resume setup if a download is interrupted. Execution-policy bypass applies only to that invocation.

No paid API key is required. Application-managed runtimes, weights, uploads, indexes, logs, caches, and temporary files are stored beneath the cloned project directory.

### 3. Use the assistant

Open **http://127.0.0.1:8501**, upload PDFs, and ask a question.

Try the included **fictional** `tests/fixtures/sample_policy.pdf` with:

- “What minimum attendance is required to sit examinations?”
- “What is the deadline for requesting an examination review?”
- “What is the university registrar's telephone number?” — the demo does not contain this information.

For a fee document, specify the relevant programme, semester, category, and accommodation. If important details are missing, the supported fee flow asks for clarification in the same question box.

### 4. Start or stop later

Double-click **Start.bat** to start the local services and **Stop.bat** to stop them. They run as background processes; closing the browser does not shut them down. Start them again after restarting the computer.

The virtual environment is tied to its installation path. If moving the checkout, recreate `.venv` using setup rather than copying an existing environment.

## Architecture

```mermaid
flowchart TD
    A[Upload policy PDFs] --> B[Text extraction or local OCR]
    B --> C[Section passages and validated fee records]
    C --> D[Local embeddings and Chroma index]
    E[Question] --> F{Complete fee request?}
    F -->|Supported table| G[Resolve scope and validate Decimal arithmetic]
    F -->|General policy question| H[Dense plus BM25 retrieval]
    D --> G
    D --> H
    H --> I[Source labels and token-budgeted context]
    I --> J[Qwen3 1.7B through Ollama]
    J --> K[Citation validation or insufficient evidence]
    G --> L[Answer with source-page evidence]
    K --> L
```

General policy questions follow the four RAG stages: **indexing, retrieval, augmentation, and generation**. Complete-fee questions have a separate calculation route so a tuition-only passage cannot be presented as a complete fee total.

See [Architecture](docs/ARCHITECTURE.md) for the implementation details and [File guide](docs/FILE_GUIDE.md) for every source module and script.

## Technology stack

| Responsibility | Technology |
|---|---|
| Language | Python 3.11 |
| Interface | Streamlit |
| Pipeline orchestration | LangChain LCEL |
| Embeddings | sentence-transformers/all-MiniLM-L6-v2 |
| Vector storage | Chroma |
| Keyword retrieval | rank-bm25 |
| LLM | qwen3:1.7b |
| Model serving | Portable Ollama; local endpoint on port 11435 |
| PDF and OCR | pypdf, pypdfium2, RapidOCR, ONNX Runtime, OpenCV |
| Structured data and calculations | Pydantic, Python Decimal |
| Evaluation and tests | Ragas, pytest, Streamlit AppTest |
| Deployment configuration | Docker and Docker Compose |

## Project layout

```text
app.py                    Streamlit upload, question, answer, and source UI
src/policy_assistant/      Ingestion, retrieval, fee handling, generation, evaluation
scripts/                  Setup, downloads, service management, verification
tests/                    Automated checks and fictional fixtures
evaluation/questions.jsonl Fictional questions and reference answers
docs/                     Architecture, file guide, testing, and deployment notes
.github/workflows/        Automated regression-test workflow
.env.example              Safe configuration template
data/metadata.example.json Optional filename-to-policy scope example
requirements.in           Direct dependency constraints
requirements.txt          Tested direct dependency versions
requirements.lock.windows.txt Complete Windows dependency lock
Dockerfile, compose.yaml  Container deployment configuration
Start.bat, Stop.bat       Local Windows service launchers
```

The following directories are created locally and **are not included in Git**: `.venv/`, `models/`, `runtime/`, `cache/`, `downloads/`, `data/uploads/`, and `data/indexes/`. Your `.env`, uploaded policy PDFs, OCR caches, and evaluation output remain local. Only the explicitly fictional sample PDF is tracked.

## Fee-table handling

For supported layouts, OCR coordinates connect fee labels to semester columns. A schedule is accepted only when the extracted components reconcile with the printed day-scholar total. Hostel rent is checked against the difference between the printed hostel and day-scholar totals.

The fee service resolves programme, semester, category, accommodation, funding, academic year, and admission batch. It applies only an explicitly documented applicable exemption, calculates with `Decimal`, preserves admission-scheme exclusions, and presents verified shared/single room alternatives when needed.

The code does **not** hardcode a university's fee amounts. Missing mess charges, unsupported remission rules, ambiguous tables, or inconsistent totals are reported rather than guessed. The fictional fee fixture tests the parser and calculation rules; it is not an official fee notice.

## Configuration

Copy `.env.example` to `.env`, edit it, and restart the services. Important defaults:

| Setting | Default | Purpose |
|---|---|---|
| RAG_MODEL | qwen3:1.7b | Downloaded Ollama model |
| RAG_OLLAMA_URL | http://127.0.0.1:11435 | Local model endpoint |
| RAG_CONTEXT_TOKENS | 2048 | Total model context allocation |
| RAG_OUTPUT_TOKENS | 320 | Maximum generated output tokens |
| RAG_TOP_K | 4 | Final retrieved-passage limit |
| RAG_MIN_SIMILARITY | 0.20 | Initial dense-retrieval cutoff |
| RAG_MAX_FILES | 10 | PDFs per upload set |
| RAG_MAX_UPLOAD_MB | 40 | Total upload limit in MB |
| RAG_MAX_PAGES | 300 | Maximum pages per PDF |
| RAG_OCR_ENABLED | true | Enable scanned-page recognition |

The full configuration template includes OCR settings. Streamlit separately limits each individual upload to 20 MB.

For optional policy scope, copy `data/metadata.example.json` to `data/metadata.json` and replace the example filename and metadata. The service exposes `ask(..., programme=..., academic_year=...)`; the minimal UI searches the current uploaded policy set. Programme/year filters include matching and shared `ALL` policies.

## Tests and evaluation

After setup, run:

```powershell
. .\scripts\project_env.ps1
.\.venv\Scripts\python.exe -m pytest --basetemp=runtime\tmp\pytest
.\.venv\Scripts\python.exe -m pip check
```

The suite includes real local OCR, mixed PDFs, page tracking, actual Chroma filters, citation checks, fee arithmetic and exemptions, clarification follow-ups, and minimal UI startup. Unit/regression tests do not require a running Qwen service, but they do require the downloaded embedding/tokenizer/OCR assets.

For live-model integration checks, start the services and run:

```powershell
.\.venv\Scripts\python.exe scripts\smoke_test.py
.\.venv\Scripts\python.exe scripts\verify_ui.py
.\.venv\Scripts\python.exe scripts\evaluate.py
```

Ragas evaluates **context precision** and **answer faithfulness** using a local Qwen judge. These scores are approximate; the demo dataset verifies the evaluation flow and is not a measured accuracy benchmark for a university corpus.

See [Testing and evaluation](docs/TESTING.md) for prerequisites, optional reference-document checks, and CI behavior.

## Deployment status

**Implemented and tested locally on Windows.** Docker/Compose configuration is included for server deployment; a Docker build and cloud deployment have not been performed as part of the local verification.

Container setup needs local embedding, tokenizer, OCR, and Qwen assets, which are deliberately not stored in this repository. See [Deployment](docs/DEPLOYMENT.md) before running `docker compose up --build -d`.

## Limitations and data handling

- A small CPU model can be slow and can still make mistakes; a valid citation ID does not prove every claim is supported.
- OCR and section detection are heuristic. Blurry scans, handwriting, complex tables, and scripts outside the OCR models' capabilities may not work reliably.
- The fee parser supports validated layouts rather than arbitrary financial tables.
- Browser sessions have separate indexes, but this local prototype has no account login, access-control service, or automatic document-retention policy.
- Uploaded PDFs and indexes persist under `data/`. OCR text and coordinates persist under `cache/ocr/`; include those caches when removing retained document data.
- Current local services are intended for a single machine. Multi-user/public hosting needs authentication, resource limits, and a suitable serving architecture.

## Contributing and license

See [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md).

Project source code is licensed under the [MIT License](LICENSE). Dependencies and model weights retain their respective upstream licenses; see [Third-party notices](THIRD_PARTY_NOTICES.md).
