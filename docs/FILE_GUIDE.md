# File guide

## Application modules

All package modules live under `src/policy_assistant/`.

| File | Responsibility |
|---|---|
| `__init__.py` | Package marker. |
| `config.py` | Shared environment-based settings, model paths, context limits, and OCR limits. |
| `environment.py` | Configure project-local cache/temp paths and disable supported telemetry/tracing. |
| `schemas.py` | Upload/corpus types, validated answer and citation models, and user-facing errors. |
| `ingestion.py` | Validate PDFs, extract text/OCR, preserve sections/tables and page provenance, and create passages. |
| `ocr.py` | Prepare/load local OCR weights, render/deskew pages, group text rows, and cache OCR geometry. |
| `fee_tables.py` | Interpret supported semester columns, validate printed sums/rents, and build structured fee evidence. |
| `fees.py` | Resolve fee scope, request clarification, apply explicit exemptions, and calculate totals using Decimal. |
| `embeddings.py` | Load the local Sentence Transformer and embedding/generation tokenizers without runtime downloads. |
| `vector_store.py` | Fingerprint uploads, isolate session indexes, persist Chroma data, and reuse completed manifests. |
| `retrieval.py` | Build programme/year filters, normalize query terms, combine dense/BM25 rankings, and select passages. |
| `prompts.py` | Define evidence-grounding instructions and structured answer requirements. |
| `llm.py` | Configure local Ollama/Qwen generation and CPU-oriented limits. |
| `pipeline.py` | Compose LangChain retrieval/augmentation/generation, budget context, and validate citations/output. |
| `service.py` | Shared index/ask interface, fee routing, Ollama availability checks, and generation serialization. |
| `evaluation.py` | Adapt the local Qwen model to the Ragas evaluator and validate evaluator output. |

## Root files

| File | Responsibility |
|---|---|
| `app.py` | Minimal Streamlit upload/question/answer UI and session-specific clarification state. |
| `Start.bat`, `Stop.bat` | Launch or stop the project-owned local services. |
| `.streamlit/config.toml` | Local bind address, upload limit, privacy-related options, and minimal theme. |
| `.env.example` | Safe settings template; copy to ignored `.env` for customization. |
| `pyproject.toml` | Python package metadata and pytest configuration. |
| `requirements.in` | Direct dependency constraints used for packaging and updates. |
| `requirements.txt` | Tested direct dependency pins, also used by the container. |
| `requirements.lock.windows.txt` | Complete tested Windows environment, including CPU PyTorch. |
| `Dockerfile` | Non-root Streamlit image definition; expects local model assets. |
| `compose.yaml` | Separate app/Ollama services, health checks, loopback port mapping, and persistent mounts. |
| `.dockerignore` | Keep runtime/private data out of the Docker build context. |
| `.gitignore` | Exclude local secrets, documents, models, caches, runtimes, and generated outputs from Git. |
| `.gitattributes` | Source/script line endings and binary PDF handling. |
| `data/metadata.example.json` | Fictional filename-to-programme/year mapping example. |

## Scripts

All scripts below live under `scripts/`.

| File | Responsibility |
|---|---|
| `setup.ps1` | Windows bootstrap: portable runtime, environment, dependencies, models, and startup. |
| `project_env.ps1` | Configure child-process paths and create local runtime/cache directories. |
| `download_python.ps1` | Download/extract portable Python and verify a published checksum when available. |
| `download_ollama.ps1` | Download the portable Ollama archive and verify its published checksum when available. |
| `extract_ollama.py` | Extract the CPU runtime while skipping unneeded accelerator libraries. |
| `download_models.py` | Download embeddings/tokenizer and optionally Qwen; prepare packaged OCR weights. |
| `prepare_ocr.py` | Prepare local OCR models from the installed package. |
| `manage.py` | Start/stop owned background services, check readiness, and record process identity. |
| `lock_dependencies.py` | Record installed direct versions and the complete Windows pip lock. |
| `smoke_test.py` | Generate a fictional PDF and verify actual local-model answers and abstention. |
| `verify_ui.py` | Exercise real PDF bytes, indexing, Qwen answers, sources, and abstention through AppTest. |
| `verify_ocr.py` | Check OCR/page evidence and a real Qwen answer on an operator-supplied scanned PDF. |
| `verify_fees.py` | Optional reference-specific full-PDF fee regression; see the reference requirements in TESTING. |
| `verify_fees_ui.py` | Optional reference-specific fee clarification/room/mess flow through AppTest. |
| `verify_bundle.py` | Check Windows-local runtime assets, project-contained paths, and Compose configuration structure. |
| `evaluate.py` | Run sequential Ragas evaluation and save metric/error reports. |

## Tests and example data

| File | Responsibility |
|---|---|
| `tests/conftest.py` | Set package imports and project-contained test paths. |
| `tests/test_ingestion.py` | PDF validation, chunk limits, scope metadata, and source-page tracking. |
| `tests/test_ocr.py` | Actual local OCR, mixed PDFs, native-text fast path, and table-row formatting. |
| `tests/test_retrieval.py` | Actual Chroma programme/year filtering including shared policies. |
| `tests/test_pipeline.py` | Context budgets, citation IDs, abstention, malformed/truncated generation, and question validation. |
| `tests/test_fees.py` | Semester extraction, exemptions/exclusions, arithmetic, accommodation, scope, and follow-ups. |
| `tests/test_ui.py` | Minimal Streamlit startup without documents/model calls. |
| `tests/pdf_factory.py` | Generate clearly fictional text-based policy PDFs. |
| `tests/fee_fixture.py` | Generate clearly fictional OCR-like table regions for deterministic fee regressions. |
| `tests/fixtures/sample_policy.pdf` | Generated fictional demo policy; not an official notice. |
| `tests/fixtures/fee_table_ocr.json` | Generated fictional table geometry; no uploaded document is required. |
| `evaluation/questions.jsonl` | Fictional demo questions and reference answers, including an unanswerable question. |

## Repository support

- `README.md`: project overview, fresh-clone setup, features, examples, and limitations.
- `docs/ARCHITECTURE.md`: indexing, routing, retrieval, generation, and storage design.
- `docs/TESTING.md`: offline regression checks, live-model integration checks, and evaluation caveats.
- `docs/DEPLOYMENT.md`: local services, container prerequisites, and hosting boundaries.
- `CONTRIBUTING.md`: development workflow and contribution expectations.
- `SECURITY.md`: local data behavior and safe vulnerability reporting.
- `LICENSE`: MIT license for the project source.
- `THIRD_PARTY_NOTICES.md`: upstream runtime/model/dependency ownership.
- `CHANGELOG.md`: release history.
- `.github/workflows/tests.yml`: Windows regression workflow with pinned GitHub Actions.
