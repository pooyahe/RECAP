# RECAP

**R**eal-time **E**xtraction of **C**onversation **A**nd **P**oints

RECAP is a self-hosted meeting transcription and memo-generation app. It records or uploads meeting audio, creates a transcript, optionally applies speaker diarization, and generates a structured memo with summary, decisions, action items, open questions, and next steps.

The project is designed to run inside your own environment. Audio stays on your infrastructure, model inference is local, and the large model files are intentionally **not** stored in Git.

This is an open-source portfolio project by **Dr. Pouya Hedayati**, not a commercial hosted service. Use, modification, and redistribution are permitted under the MIT License as long as the copyright/license notice is preserved. Keep `NOTICE` with forks or redistributed copies to identify the original author and source project.

## Why Local?

Meeting audio often contains names, decisions, customer context, and sensitive operational details. RECAP keeps recording, transcription, and memo generation on infrastructure you control instead of sending meeting data to a third-party transcription or LLM API.

## 5-Minute Demo Branch Quickstart

This `Demo-Branch` includes a lightweight demo compose file so visitors can see the UI and try transcription quickly. It uses Faster-Whisper `tiny`, skips diarization, and falls back to a local heuristic memo if no GGUF LLM is present. The tiny model may be downloaded into a Docker volume on first run; use the full local-only setup below for private/offline deployments.

```bash
docker compose -f docker-compose.demo.yml up --build
```

Open `http://localhost:8000/`. When prompted for the access key, enter:

```text
demo-local-key
```

The demo prioritizes fast setup over transcript quality. Larger local models improve quality and enable better production-style behavior.

### Demo With Auto-Downloaded Local LLM

The default demo above only starts `recap-demo`; it does not download or load the GGUF LLM. It can still create a local heuristic memo, but Qwen-backed memo generation is only enabled by the optional `llm` profile.

If you also want local LLM memo generation in the demo, this branch includes an opt-in LLM profile. It starts `recap-demo-llm`, downloads the Qwen2.5 1.5B Q4 GGUF into a Docker volume, and uses it as `SUMMARISER_MODEL_PATH`:

```bash
docker compose -f docker-compose.demo.yml --profile llm up --build recap-demo-llm
```

Model used:

```text
https://huggingface.co/bartowski/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/Qwen2.5-1.5B-Instruct-Q4_K_M.gguf
```

This is still a large download, but much smaller than a 7B model. The model is stored in the `recap-demo-llm` Docker volume and reused on later runs. It is not committed to Git and not baked into the image.

To check whether the LLM demo has been initialized, look for the `recap-demo-llm` container and the `ready_meeting_memo_app_recap-demo-llm` Docker volume. If only `recap-demo` and `ready_meeting_memo_app_recap-demo-cache` exist, the lightweight ASR demo is running but Qwen has not been downloaded yet.

## What the app does

- Transcribes audio with Whisper / Faster-Whisper
- Optionally performs speaker diarization with pyannote
- Generates a meeting memo with a local GGUF LLM
- Provides a browser UI for recording, uploading, transcription, and memo generation
- Supports HTTPS startup with the included scripts

## Repository structure

```text
.
├── README.md
├── UI_SETUP.md
├── start_server.sh
├── start_server_https.sh
├── stop_server.sh
├── generate_ssl_cert.sh
├── meeting_memo/
├── meeting_memo_realtime/
│   ├── server.py
│   ├── summarizer_llm.py
│   ├── transcriber_whisper.py
│   ├── diarizer_pyannote.py
│   ├── templates/
│   ├── static/
│   └── models/
├── deploy/
├── nginx/
└── systemd/
```

## Models: what to download and where to put them

The repo excludes the real model files because they are too large for Git.

### 1. Whisper model

Put the local Faster-Whisper model here:

```text
meeting_memo_realtime/models/whisper/small/
```

Then set:

```bash
WHISPER_MODEL_PATH=./meeting_memo_realtime/models/whisper/small
```

### 2. Diarization model

Put the local diarization model files here:

```text
meeting_memo_realtime/models/diarizer/model/
```

Then set:

```bash
DIARIZATION_MODEL_PATH=./meeting_memo_realtime/models/diarizer/model
```

### 3. LLM model for memo generation

Recommended:
- Quantized GGUF model such as:
  - `Mistral-7B-Instruct` (4-bit GGUF)

Put it here:

```text
meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf
```

Then set:

```bash
SUMMARISER_MODEL_PATH=./meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf
```

## Recommended local model layout

```text
meeting_memo_realtime/models/
├── README.md
├── whisper/
│   ├── README.md
│   └── small/
├── diarizer/
│   ├── README.md
│   └── model/
└── llm/
    ├── README.md
    └── mistral-7b-instruct-q4.gguf
```

There are also setup README files inside:
- `meeting_memo_realtime/models/README.md`
- `meeting_memo_realtime/models/whisper/README.md`
- `meeting_memo_realtime/models/diarizer/README.md`
- `meeting_memo_realtime/models/llm/README.md`

## Environment configuration

Create either:
- `.env`
- or `deploy/meetingmemo.env`

Example:

```bash
WHISPER_MODEL_PATH=./meeting_memo_realtime/models/whisper/small
DIARIZATION_MODEL_PATH=./meeting_memo_realtime/models/diarizer/model
SUMMARISER_MODEL_PATH=./meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf
CUDA_HOME=/usr/local/cuda
LD_LIBRARY_PATH=/usr/local/cuda/lib64
```

Default export:
- The UI exports memo and transcript as a local `.txt` download.
- Screenshots are not included in the `.txt` export.

## How to start the app

The app can now be started the same way on Windows, Linux, or macOS through the Python launcher:

```bash
python server_control.py start --https
```

That command:
- loads `.env` and `deploy/meetingmemo.env` if present
- creates self-signed certificates if they do not exist yet
- starts the FastAPI server in the background
- writes logs to `server_https.log`

For plain HTTP instead of HTTPS:

```bash
python server_control.py start --http --port 8000
```

For any server reachable from another machine, set a shared access key:

```bash
RECAP_API_KEY=replace-with-a-long-random-key
```

The browser UI asks for this key when protected compute endpoints are called. API docs are disabled by default; set `RECAP_ENABLE_DOCS=1` only for local development.

RECAP intentionally ignores client-supplied `X-Forwarded-For` for authentication and rate limiting. When using the bundled nginx proxy, `X-Real-IP` is trusted only from the local proxy connection. Keep nginx `client_max_body_size` enabled for the strongest early upload rejection; the FastAPI app also rejects oversized uploads after receive as a second guard.

## Docker setup

Docker gives you the same host setup on Windows, Linux, and macOS as long as Docker Desktop or Docker Engine is available.

1. Create your runtime env file:

```bash
cp deploy/meetingmemo.env.example deploy/meetingmemo.env
```

Set `RECAP_API_KEY` in that file before starting Docker. Compose refuses to start without it.

2. Put your local models under:

```text
meeting_memo_realtime/models/
```

3. Start the default HTTP container:

```bash
RECAP_API_KEY=replace-with-a-long-random-key
docker compose up --build recap
```

For an NVIDIA GPU host, use the GPU override:

```bash
RECAP_API_KEY=replace-with-a-long-random-key
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build recap
```

4. Open:

```text
http://localhost:8000/
```

The compose file mounts these host folders into the container:
- `./meeting_memo_realtime/models` for Whisper, diarization, and GGUF model files
- `./certs` for optional HTTPS certificates

If you want container-managed HTTPS with a self-signed certificate:

```bash
RECAP_API_KEY=replace-with-a-long-random-key
docker compose --profile https up --build recap-https
```

For HTTPS on an NVIDIA GPU host:

```bash
RECAP_API_KEY=replace-with-a-long-random-key
docker compose -f docker-compose.yml -f docker-compose.gpu.yml --profile https up --build recap-https
```

Then open:

```text
https://localhost:8443/
```

Notes:
- The default Docker service uses HTTP because TLS is usually terminated by a reverse proxy or ingress in container deployments.
- The `recap-https` profile generates self-signed certs inside the mounted `certs/` directory if they do not exist yet.
- `docker-compose.gpu.yml` switches the build to `Dockerfile.gpu` and reserves an NVIDIA GPU device for Docker hosts that support GPU workloads.
- The GPU image expects NVIDIA driver support on the host plus Docker GPU support such as Docker Desktop GPU integration or NVIDIA Container Toolkit.
- The GPU build compiles `llama-cpp-python` with CUDA and installs CUDA-enabled PyTorch wheels for pyannote.
- To stop the stack, run `docker compose down`.

### Option 1: HTTP

```bash
python server_control.py start --http --port 8000
```

This starts the app on:

```text
http://localhost:8000/
```

### Option 2: HTTPS

```bash
python server_control.py start --https
```

This starts the app on:

```text
https://localhost:8443/
```

Notes:
- The Python launcher creates a self-signed certificate if needed.
- The browser will show a security warning for the self-signed cert.
- The default startup uses **1 worker** to avoid loading GPU-heavy models multiple times.

## How to stop the app

```bash
python server_control.py stop --https
```

Check status with:

```bash
python server_control.py status --https
```

## Typical setup steps for a new user

1. Clone the repository
2. Create and activate a Python virtual environment
3. Install dependencies
4. Download the required models
5. Put the models into the paths shown above
6. Create `.env` or `deploy/meetingmemo.env`
7. Start the app with `python server_control.py start --https`
8. Open the UI in the browser

## Example installation

```bash
git clone <repo-url>
cd Audio2Memo
python3 -m venv .venv
source .venv/bin/activate
pip install -r meeting_memo_realtime/requirements.txt
cp deploy/meetingmemo.env.example deploy/meetingmemo.env
# edit deploy/meetingmemo.env
python server_control.py start --https
```

## UI and usage

The web UI supports:
- microphone recording
- file upload
- consent confirmation
- speaker diarization toggle
- timestamps toggle
- live transcript display
- memo generation after transcription
- server busy indicator

## Notes for long meetings

Long transcripts can exceed the LLM context window. The app now uses chunked memo generation for long meetings so memo creation remains usable for longer sessions.

## Important notes

- Model files are **not committed** to the repository
- Local certs, logs, caches, and virtual environments are also excluded
- For fully offline use, store all models locally and configure their paths via environment variables
- RECAP does not use third-party model APIs or tokens at runtime

## More detailed docs

- `meeting_memo_realtime/README.md`
- `UI_SETUP.md`
- `meeting_memo_realtime/models/README.md`

Legacy Bash wrappers are still available on Unix-like systems:
- `./start_server_https.sh`
- `./stop_server.sh`
- `./generate_ssl_cert.sh`
