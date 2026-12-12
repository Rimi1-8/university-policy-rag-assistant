# Architecture

## Design goals

Run policy Q&A locally on modest hardware, retain source-page evidence, keep the UI minimal, and abstain when the required evidence is missing. The default local configuration uses one CPU-served Qwen3 1.7B model and a small retrieval context.

## 1. Upload and indexing

`app.py` assigns a browser-session UUID and fingerprints the upload set. `AssistantService.index()` delegates to `vector_store.index_uploads()`.

An index signature includes document hashes, extraction schema, chunk settings, OCR settings, and optional policy metadata. A file lock protects index creation. Completed indexes have a manifest and are reused within the same session and signature.

Each PDF passes through:

1. Filename/type/size/page validation and rejection of encrypted PDFs.
2. Native text extraction with pypdf.
3. Scanned-page rendering with pypdfium2 when native text is insufficient.
4. Deskewing with OpenCV and local recognition with RapidOCR/ONNX Runtime.
5. Section detection and token-aware recursive splitting, preserving PDF pages and labels.
6. Local all-MiniLM-L6-v2 embeddings and Chroma persistence.

OCR is performed a page at a time. Content-hashed OCR geometry is cached under `cache/ocr/` and can be reused during reindexing. OCR model execution and PDF rendering have locks.

Normal passage metadata includes document/chunk IDs, filename, section, source pages, printed page labels, OCR pages, extraction method, programme, and academic year.

## 2. Supported fee-table extraction

Fee tables need semester headers and notes together. OCR cell coordinates identify the semester columns and associate numeric cells with row labels.

The parser requires consistent first/last semester anchors and column count. It accepts a semester only when its observed charge components sum to the printed day-scholar total. Hostel rent must agree with the difference between the printed hostel and day-scholar totals.

A validated record contains programme aliases, funding, academic year, admission batch, semester, components, tuition, accommodation options, explicit exemption categories/exclusions, and source notes. A short embedding summary points to full parent evidence in metadata.

This parser recognizes supported layouts; arithmetic consistency is useful validation, not proof that every OCR cell or scope label is correct.

## 3. Question routing

`AssistantService.ask()` validates the question and first checks whether it is a complete-fee request.

### Fee calculation route

`fees.py` extracts the required scope from the current question and any previous fee clarification context. It loads verified schedules and narrows them by programme, semester, funding, academic year, and batch.

Missing or conflicting information produces a clarification. The browser retains the fee scope for a short follow-up such as “regular programme” or “single room”; a changed upload set clears it.

The route applies only an explicit supported exemption, preserves exclusions, calculates using Decimal, and reconciles the adjusted total with the printed totals. It shows verified alternatives if room type is missing, and refuses unsupported requested additions such as unlisted mess charges.

These answers are generated from verified records and Python arithmetic, without asking Qwen to calculate fees.

### General policy route

General questions require a reachable Ollama endpoint and the configured downloaded model.

1. Retrieve dense candidates from Chroma, applying optional programme/year filters and the similarity cutoff.
2. Rank exact-keyword candidates using BM25Plus.
3. Fuse the rankings using reciprocal-rank fusion and retain up to `top_k` passages.
4. Expand structured hits to complete parent evidence and deduplicate parent IDs.
5. Add source labels and fit complete passages into the Qwen tokenizer's context budget.
6. Invoke the LangChain LCEL prompt/model/parser pipeline.

The service serializes general-model requests to keep the local resource footprint bounded.

## 4. Generation and validation

The prompt instructs Qwen to use the provided evidence and return a structured answer/status with source IDs. Pydantic parses the output.

The pipeline rejects truncated output and invalid/missing citation IDs. It resolves allowed IDs to filename, section, and page evidence. If passages cannot fit the context budget, it removes whole lower-ranked passages rather than silently cutting a policy sentence. No usable evidence results in abstention.

Citation validation establishes that references point to retrieved passages. It does not automatically verify the factual support of every generated claim.

## 5. Evaluation

The same service is used by the UI, integration scripts, and Ragas evaluation. Ragas receives actual retrieved contexts and generated answers. Its local Qwen judge evaluates context precision and faithfulness sequentially.

Undefined metrics, invalid evaluator output, and evaluator overflow are reported as errors. Expected abstention is checked separately. A small model evaluating its own output is an approximate signal, so manually reviewed references and human audits remain necessary.

## Storage and lifecycle

| Location | Contents | Committed? |
|---|---|---|
| `data/uploads/` | Uploaded PDF bytes | No |
| `data/indexes/` | Session-specific Chroma indexes and manifests | No |
| `data/metadata.json` | Optional local policy-scope mapping | No |
| `cache/ocr/` | Shared content-hashed OCR text and geometry | No |
| `models/` | Generation, embedding, tokenizer, and OCR assets | No |
| `runtime/` | Portable tools, logs, process records, temporary reports | No |
| `evaluation/results/` | Generated evaluation reports | No |
| `tests/fixtures/` | Explicitly fictional reproducible test data | Yes |

Windows launchers manage the processes they own using recorded PID and creation time. They check identity before shutdown to avoid stopping unrelated applications. Browser closure does not stop the services.

For public/multi-user hosting, externalize storage and inference, introduce authenticated document authorization, queue ingestion work, enforce resource limits, and monitor concurrency. Those changes are future work.
