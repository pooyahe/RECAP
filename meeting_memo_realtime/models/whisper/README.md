# Whisper model placement

Place the local Faster-Whisper model directory here if you want offline ASR.

Recommended local path:

```text
meeting_memo_realtime/models/whisper/small/
```

Then set:

```bash
WHISPER_MODEL_PATH=./meeting_memo_realtime/models/whisper/small
```

Notes:
- The current default in the app is `guillaumekln/faster-whisper-small`.
- If you keep that default, the model is downloaded/cached by Faster-Whisper instead of being read from this folder.
- For a fully offline deployment, download the model once and point `WHISPER_MODEL_PATH` to the local folder.
