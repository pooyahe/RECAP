# Meeting Memo Realtime Application

This repository provides a complete, **self‑hosted** meeting assistant capable of transcribing audio, performing speaker diarisation and generating a structured meeting memo.  It is designed to run entirely on your own hardware with zero data leaving your network.  The application uses local machine‑learning models (Whisper for speech‑to‑text, Pyannote for diarisation and a 7B‑class large language model for summarisation) and falls back to heuristic methods when models are unavailable.

## Key features

- **Realtime audio streaming** – remote clients can stream audio over the network (WebSocket) to a Windows, Linux, or macOS host.  The server performs voice activity detection (VAD), incremental transcription and optionally diarisation as the meeting unfolds.
- **GPU default, CPU fallback** – if a GPU is detected (e.g. an RTX Ada 8 GB) the server runs Whisper and other models on the GPU.  If no GPU is available, it automatically falls back to CPU with smaller models.
- **Zero external egress** – all models are loaded from the local `models/` directory and no network calls are made during processing.  You can block outbound traffic on the host for extra assurance.
- **Structured memo output** – after each meeting the server produces a JSON memo summarising the discussion, including decisions, action items, open questions and next steps.
- **Modular design** – separate modules handle transcription, diarisation and summarisation; you can replace or extend them with different models as needed.

## Directory structure

```
meeting_memo_realtime/
├── README.md                – this file
├── requirements.txt         – Python dependencies
├── models/                  – place your downloaded model files here
│   └── README.md            – instructions for downloading models
├── transcriber_whisper.py   – local Whisper wrapper with GPU/CPU fallback
├── diarizer_pyannote.py     – local Pyannote diarisation wrapper
├── summarizer_llm.py        – local LLM summariser wrapper with fallback heuristics
├── server.py                – FastAPI server exposing audio streaming and memo endpoints
├── pipeline.py              – command‑line interface for processing audio files
└── tests/
    └── sample_transcript.txt – sample transcript used for testing
```

## Installation

1. **Clone the repository** on your target machine.
2. **Create a virtual environment** and install dependencies:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

3. **Prepare the required local models** (see `models/README.md`).

     RECAP does not download models at runtime. Put the model files in the local `models/` directory or set these environment variables in `.env` or `deploy/meetingmemo.env`:

```bash
WHISPER_MODEL_PATH=./meeting_memo_realtime/models/whisper/small
DIARIZATION_MODEL_PATH=./meeting_memo_realtime/models/diarizer/model
SUMMARISER_MODEL_PATH=./meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf
```

     See `models/README.md` for the expected folder structure and exact filenames.

4. (Optional) **Configure your firewall** to deny all outbound connections. The server does not require internet access for normal operation.

## Running the server

Start the FastAPI server on your machine (GPU optional):

```bash
python server_control.py start --https
```

For plain HTTP:

```bash
python server_control.py start --http --port 8000
```

Set `RECAP_API_KEY` for any deployment reachable from another machine. Protected compute endpoints require this shared key, and the browser UI will prompt for it when needed. API docs are disabled by default; set `RECAP_ENABLE_DOCS=1` only for local development.

RECAP ignores client-supplied `X-Forwarded-For` for authentication and rate limiting. With the bundled nginx proxy, the app only uses `X-Real-IP` when the immediate peer is the local proxy. Keep nginx `client_max_body_size` enabled for early upload rejection; the app also enforces its own upload cap after receive.

Docker users can run the same app cross-platform with:

```bash
RECAP_API_KEY=replace-with-a-long-random-key
docker compose up --build recap
```

On NVIDIA GPU hosts, use the GPU override:

```bash
RECAP_API_KEY=replace-with-a-long-random-key
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up --build recap
```

Or HTTPS with the optional profile:

```bash
RECAP_API_KEY=replace-with-a-long-random-key
docker compose --profile https up --build recap-https
```

GPU plus HTTPS:

```bash
RECAP_API_KEY=replace-with-a-long-random-key
docker compose -f docker-compose.yml -f docker-compose.gpu.yml --profile https up --build recap-https
```

The server exposes the following endpoints:

- `POST /process/file` – accept a single audio file (WAV/MP3) and return a structured memo as JSON.
- `POST /stream/start` – open a WebSocket stream for realtime audio.  This route returns a unique session ID.
- `POST /stream/chunk/{session_id}` – stream audio chunks (raw bytes) to the server.
- `GET /stream/status/{session_id}` – get incremental transcript and provisional memo while streaming.
- `POST /stream/finish/{session_id}` – close the stream, run final diarisation and summarisation and return the final memo.

See `server.py` for details on request/response formats.  The streaming interface uses simple JSON messages to carry audio encoded as base64.

## Command‑line usage

For offline processing of an existing audio file without running the server, use the CLI:

```bash
python -m meeting_memo_realtime.pipeline --input path/to/audio.wav --output memo.json
```

The CLI will load local models (if available) and fall back to heuristic transcription/diarisation if they are not found.

## Models

The repo intentionally excludes the large model files from Git, but it includes setup instructions under `meeting_memo_realtime/models/README.md` and subfolder READMEs.

Expected local layout:

```text
meeting_memo_realtime/models/
├── README.md
├── diarizer/
│   └── README.md
├── llm/
│   ├── README.md
│   └── mistral-7b-instruct-q4.gguf
└── whisper/
    ├── README.md
    └── small/
```

Recommended assets:

| Component | Default setting | Recommended local placement |
|---|---|---|
| Whisper ASR | `meeting_memo_realtime/models/whisper/small/` | `meeting_memo_realtime/models/whisper/small/` |
| Diarization | local files/cache | `meeting_memo_realtime/models/diarizer/model/` |
| LLM memo | `meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf` | same path |

If a local model is missing, RECAP reports that feature as unavailable or falls back to a local heuristic where supported. It will not call a third-party model service.

## Limitations

* This project provides a framework and sample code; it does **not** include the large model files themselves.  You must obtain them separately due to their size and licensing.
* Real‑time diarisation accuracy may be lower than an offline pass.  We recommend running a final diarisation pass after the meeting to refine speaker boundaries.
* CPU‑only operation with large models may incur significant latency.  Use a GPU for a smoother realtime experience.
