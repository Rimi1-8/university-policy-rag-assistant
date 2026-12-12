# Contributing

## Development setup

Follow the Windows setup steps in [README.md](README.md). Keep configuration in the ignored `.env` file and dependencies inside `.venv`.

Before a pull request:

```powershell
. .\scripts\project_env.ps1
.\.venv\Scripts\python.exe -m pytest --basetemp=runtime\tmp\pytest
.\.venv\Scripts\python.exe -m pip check
```

See [Testing](docs/TESTING.md) for checks that require running Qwen.

## Changes

- Keep the interface limited to document upload, a question field, answers, and sources unless a feature specifically needs more.
- Preserve page provenance, session isolation, programme/year filters, and explicit insufficient-evidence behavior.
- Keep fee calculations independent of generated LLM arithmetic; validate against published totals.
- Add meaningful regression coverage when fixing extraction, retrieval, or answer behavior.
- When changing dependencies, update `requirements.in` and regenerate the tested requirements and Windows lock with `scripts/lock_dependencies.py` in a verified environment.
- Describe the problem, resulting behavior, and checks in the pull request.

## Test data and privacy

Use fictional examples. Do not commit real student records, restricted university documents, uploaded PDFs, indexes, OCR caches, model weights, credentials, or local runtime logs. The repository's sample PDF is deliberately fictional.

By submitting a contribution, you agree that it may be distributed under the repository's MIT license.
