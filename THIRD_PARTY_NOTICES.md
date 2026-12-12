# Third-party notices

The MIT license in this repository applies to the project's own source and documentation. It does not replace the licenses of Python dependencies, external runtimes, model weights, or uploaded policy documents.

Setup obtains these assets from their upstream projects:

| Asset | Upstream |
|---|---|
| Portable Python builds | [python-build-standalone](https://github.com/astral-sh/python-build-standalone) |
| Ollama runtime | [Ollama](https://github.com/ollama/ollama) |
| Generation model and tokenizer | [Qwen3-1.7B model card](https://huggingface.co/Qwen/Qwen3-1.7B) |
| Embedding model | [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| OCR code and packaged models | [RapidOCR](https://github.com/RapidAI/RapidOCR) |

Dependency names and tested versions are recorded in the requirements files. Consult each dependency's installed metadata and upstream license before redistribution.

Model weights, portable runtime archives, and uploaded documents are not distributed in this Git repository. Keep their upstream license files when transferring a local installation or preparing a container image.

The sample policy PDF is generated from fictional statements in `tests/pdf_factory.py`. The fee OCR fixture is generated from fictional test data in `tests/fee_fixture.py`. Neither is an official university policy.
