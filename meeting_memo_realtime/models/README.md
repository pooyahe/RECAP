# Model Setup

This folder is included in the repo only as a placement guide. The real model files are intentionally excluded from Git because they are too large.

## Expected Layout

```text
meeting_memo_realtime/models/
├── README.md
├── diarizer/
│   ├── README.md
│   └── model/
├── llm/
│   ├── README.md
│   └── mistral-7b-instruct-q4.gguf
└── whisper/
    ├── README.md
    └── small/
```

## Local-Only Runtime

RECAP does not download models at runtime and does not send meeting data to third-party services. Put the model files on the machine before starting the server.

Default paths:

```bash
WHISPER_MODEL_PATH=./meeting_memo_realtime/models/whisper/small
DIARIZATION_MODEL_PATH=./meeting_memo_realtime/models/diarizer/model
SUMMARISER_MODEL_PATH=./meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf
```

If a required local model is missing, the feature fails locally or falls back to a local heuristic where supported. It will not fetch from Hugging Face or another service.
