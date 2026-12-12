# Testing and evaluation

## Regression suite

First complete setup or download the embedding/tokenizer/OCR test assets in an environment with the dependencies installed:

```powershell
. .\scripts\project_env.ps1
.\.venv\Scripts\python.exe scripts\download_models.py --embeddings-only
.\.venv\Scripts\python.exe -m pytest --basetemp=runtime\tmp\pytest
.\.venv\Scripts\python.exe -m pip check
```

Despite its name, `--embeddings-only` prepares the embedding model, Qwen tokenizer, and packaged OCR models. It skips downloading or starting the Qwen generation model.

The suite exercises native/scanned/mixed PDFs, page provenance, real local OCR, Chroma scope filters, structured-output/citation safeguards, context budgets, fee-table geometry, exemptions, totals, follow-ups, and UI startup.

Model outputs in pipeline unit tests use controlled fakes. Fee calculations intentionally do not call the LLM. These checks do not prove general LLM answer accuracy.

## Fictional fixtures

- `tests/pdf_factory.py` generates the demo text-based PDF.
- `tests/fee_fixture.py` generates a synthetic four-semester table as OCR-style coordinates/text/confidence triples.
- `tests/fixtures/` contains generated copies for repeatable tests.
- `evaluation/questions.jsonl` refers only to the fictional demo policy.

Regenerate the fee geometry with:

```powershell
.\.venv\Scripts\python.exe tests\fee_fixture.py
```

Amounts in the fixture are test inputs, not fees payable to an institution. No original uploaded university PDF or raw extracted OCR from an upload is included.

## Local Qwen integration checks

These checks require the default local model service. Start with `Start.bat` and then run:

```powershell
. .\scripts\project_env.ps1
.\.venv\Scripts\python.exe scripts\smoke_test.py
.\.venv\Scripts\python.exe scripts\verify_ui.py
```

The smoke script creates a fictional three-page policy and checks attendance, a review deadline, and unsupported-contact-information abstention. The UI script injects actual demo PDF bytes at Streamlit's upload-widget boundary, then exercises real indexing, Qwen answers, source rendering, and abstention.

AppTest verifies application behavior rather than native browser file-picker interaction. Generated outputs are written below ignored `runtime/verification/`.

## Operator-supplied documents

`scripts/verify_ocr.py` accepts a local scanned PDF and a question/expected substring:

```powershell
.\.venv\Scripts\python.exe scripts\verify_ocr.py --pdf path\to\policy.pdf --question "Which academic year applies?" --expected "2026-27"
```

`verify_fees.py` and `verify_fees_ui.py` are optional reference-specific integration scripts from the original local validation. Their assertions expect a particular regular M.Tech semester-3 fee schedule, year/batch, room totals, and PDF page. That source PDF is not distributed. They are **not** generic pass/fail checks for arbitrary fee PDFs; update their reviewed expectations before using another corpus. The default regression suite is fully self-contained through fictional fee geometry.

## Ragas

With local services running:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate.py
```

For a reviewed corpus:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate.py --pdf path\to\policy.pdf --questions path\to\questions.jsonl
```

Each JSONL record contains:

- `question`: the user question.
- `reference`: reviewed reference answer when answerable.
- `answerable`: expected answerability.
- Optional `programme` and `academic_year` filters.

Context precision and faithfulness use the local Qwen judge. Abstention is checked separately. Invalid judge output, undefined metrics, and context/output overflow are reported as errors rather than silently counted as good scores.

Use these results to locate retrieval and grounding issues. A small local judge can be inconsistent, and evaluating its own model family introduces bias. Review references and sample judgments manually. The included demo is an evaluation-flow check, not a corpus-wide accuracy measurement.

## Continuous integration

The GitHub Actions workflow runs on Windows for pushes and pull requests to `main`, or through manual dispatch. It installs the Windows dependency lock, downloads only test assets, and runs pytest. Action implementations are pinned by commit.

It does not start Ollama, download Qwen weights, run the live-model/Ragas scripts, publish documents, or deploy the application. Hosted-runner execution is separate from the local verification reported for this project.
