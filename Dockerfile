FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RAG_PROJECT_ROOT=/app \
    PIP_CACHE_DIR=/app/cache/pip HF_HOME=/app/cache/huggingface \
    HF_HUB_DISABLE_TELEMETRY=1 ANONYMIZED_TELEMETRY=False RAGAS_DO_NOT_TRACK=true
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN python -m pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && python -m pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 1000 assistant \
    && mkdir -p /app/data /app/cache /app/runtime
COPY --chown=assistant:assistant app.py ./
COPY --chown=assistant:assistant src ./src
COPY --chown=assistant:assistant scripts ./scripts
COPY --chown=assistant:assistant .streamlit ./.streamlit
COPY --chown=assistant:assistant models/embeddings ./models/embeddings
COPY --chown=assistant:assistant models/tokenizers ./models/tokenizers
COPY --chown=assistant:assistant models/ocr ./models/ocr
RUN chown -R assistant:assistant /app
USER assistant
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)"
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.headless=true"]
