# Model setup

This folder is included in the repo only as a **placement guide**. The real model files are intentionally excluded from Git because they are too large.

## Expected layout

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

## What the app uses by default

If you do nothing, the app uses these defaults from `meeting_memo_realtime/server.py`:

- `WHISPER_MODEL_PATH=guillaumekln/faster-whisper-small`
- `DIARIZATION_MODEL_PATH=pyannote/speaker-diarization-3.1`
- `SUMMARISER_MODEL_PATH=./meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf`

That means:
- Whisper and diarization can load from Hugging Face model IDs
- the memo LLM is expected as a **local GGUF file**

## Recommended fully local setup

Put these files/folders in place:

- Whisper: `meeting_memo_realtime/models/whisper/small/`
- Diarizer: `meeting_memo_realtime/models/diarizer/model/`
- LLM: `meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf`

Then set these values in `.env` or `deploy/meetingmemo.env`:

```bash
WHISPER_MODEL_PATH=./meeting_memo_realtime/models/whisper/small
DIARIZATION_MODEL_PATH=./meeting_memo_realtime/models/diarizer/model
SUMMARISER_MODEL_PATH=./meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf
HF_TOKEN=replace-with-your-huggingface-token
```

## Recommended models

- **Whisper ASR:** Faster-Whisper `small` model directory
- **Diarization:** `pyannote/speaker-diarization-3.1`
- **Memo LLM:** quantized `Mistral-7B-Instruct` GGUF, for example `mistral-7b-instruct-q4.gguf`

## Notes

- Keep the models local on the machine; do not commit them.
- The LLM file is usually several GB in size.
- If you use Hugging Face model IDs for Whisper or diarization, network access and/or `HF_TOKEN` may be required.
- See the subfolder `README.md` files for each component.