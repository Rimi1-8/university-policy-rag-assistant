# Deployment

## Verified local Windows installation

The supported bootstrap path is described in [README.md](../README.md). It creates a project-local portable Python runtime, virtual environment, CPU Ollama runtime, model directories, and caches.

- Start: double-click `Start.bat`.
- App: **http://127.0.0.1:8501**.
- Project Ollama endpoint: **http://127.0.0.1:11435**.
- Stop: double-click `Stop.bat`.

The launcher uses hidden background processes and records process identity under ignored `runtime/processes.json`. It stops only its own matching processes. Closing the browser leaves the services running; rebooting the computer stops them.

Logs are under `runtime/logs/`. If a service fails to start, inspect those logs before rerunning setup or downloading models.

## Container configuration

Docker/Compose files are provided, but a Docker build and cloud deployment have **not** been executed as part of the verified Windows installation.

The application image runs as a non-root user. Compose provides separate app/Ollama services, health checks, persistent mounts, and a loopback-only app port.

### Required assets

A fresh Git clone deliberately omits model weights. Before building the app image, prepare:

```text
models/embeddings/all-MiniLM-L6-v2/
models/tokenizers/qwen3/
models/ocr/
```

You can copy these directories from a completed Windows setup to the server. Alternatively, in a suitable Python 3.11 environment with CPU PyTorch and `requirements.txt` installed, run:

```bash
python scripts/download_models.py --embeddings-only
```

Use `requirements.lock.windows.txt` only for Windows. Non-Windows installation and container execution need validation on the target host.

### Server preparation

On a Docker-enabled Linux host, create writable bind-mount directories. The app image uses UID 1000:

```bash
mkdir -p data cache/docker runtime/docker-app models/ollama
sudo chown -R 1000:1000 data cache/docker runtime/docker-app
```

Run those commands from the intended checkout and check the paths before changing ownership. Docker itself is a host prerequisite and is not installed by this project.

Start the model service and download Qwen if its blobs were not copied from a local installation:

```bash
docker compose up -d ollama
docker compose exec ollama ollama pull qwen3:1.7b
docker compose up --build -d app
```

If the Qwen blobs are already present under `models/ollama/`, `docker compose up --build -d` can start both services.

The container talks to Ollama on its internal port 11434. Windows uses the separate project port 11435. Compose currently pins an Ollama image version; validate image availability, dependency compatibility, and inference on your target server.

### Inspect and stop

```bash
docker compose ps
docker compose logs -f
docker compose down
```

Stopping containers preserves bind-mounted documents, indexes, caches, and model files.

## Public or multi-user hosting

The current application is a local prototype. Before public hosting, add:

- HTTPS and authenticated access through a suitable gateway/reverse proxy, preserving Streamlit WebSockets.
- Per-user authorization for document storage and retrieval.
- Upload/compute limits, queued ingestion, inference concurrency management, and monitoring.
- An explicit retention/backup policy that includes OCR caches as well as PDFs and indexes.
- Load tests and deployment validation on the actual host.

Cloud hosting improves access and operational capacity; it does not by itself improve retrieval quality or answer faithfulness.
