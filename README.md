# RECAP

**R**eal-time **E**xtraction of **C**onversation **A**nd **P**oints

RECAP is a self-hosted meeting transcription and memo-generation app. It records or uploads meeting audio, creates a transcript, optionally applies speaker diarization, and generates a structured memo with summary, decisions, action items, open questions, and next steps.

The project is designed to run inside your own environment. Audio stays on your infrastructure, and the large model files are intentionally **not** stored in Git.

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

Recommended:
- `faster-whisper-small`

Default behavior:
- The app can use the Hugging Face model ID directly:
  - `guillaumekln/faster-whisper-small`

Fully local/offline option:
- Put the local model here:

```text
meeting_memo_realtime/models/whisper/small/
```

Then set:

```bash
WHISPER_MODEL_PATH=./meeting_memo_realtime/models/whisper/small
```

### 2. Diarization model

Recommended:
- `pyannote/speaker-diarization-3.1`

Default behavior:
- The app can use the Hugging Face model ID directly:
  - `pyannote/speaker-diarization-3.1`

Fully local/offline option:
- Put the local diarization pipeline here:

```text
meeting_memo_realtime/models/diarizer/model/
```

Then set:

```bash
DIARIZATION_MODEL_PATH=./meeting_memo_realtime/models/diarizer/model
```

Note:
- If you use the Hugging Face model ID, you also need:

```bash
HF_TOKEN=your-token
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
HF_TOKEN=replace-with-your-huggingface-token
WHISPER_MODEL_PATH=./meeting_memo_realtime/models/whisper/small
DIARIZATION_MODEL_PATH=./meeting_memo_realtime/models/diarizer/model
SUMMARISER_MODEL_PATH=./meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf
CUDA_HOME=/usr/local/cuda
LD_LIBRARY_PATH=/usr/local/cuda/lib64
```

## How to start the app

### Option 1: HTTP

```bash
./start_server.sh
```

This starts the app on:

```text
http://localhost:8000/
```

### Option 2: HTTPS

```bash
./start_server_https.sh
```

This starts the app on:

```text
https://localhost:8443/
```

Notes:
- The HTTPS script creates a self-signed certificate if needed.
- The browser will show a security warning for the self-signed cert.
- The current HTTPS startup uses **4 workers**.

## How to stop the app

```bash
./stop_server.sh
```

## Typical setup steps for a new user

1. Clone the repository
2. Create and activate a Python virtual environment
3. Install dependencies
4. Download the required models
5. Put the models into the paths shown above
6. Create `.env` or `deploy/meetingmemo.env`
7. Start the app with `./start_server_https.sh`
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
./start_server_https.sh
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
- For pyannote via Hugging Face, `HF_TOKEN` is required

## More detailed docs

- `meeting_memo_realtime/README.md`
- `UI_SETUP.md`
- `meeting_memo_realtime/models/README.md`
