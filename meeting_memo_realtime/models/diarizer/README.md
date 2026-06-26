# Diarization model placement

Place the local pyannote diarization pipeline here if you want offline diarization.

Recommended local path:

```text
meeting_memo_realtime/models/diarizer/model/
```

Then set:

```bash
DIARIZATION_MODEL_PATH=./meeting_memo_realtime/models/diarizer/model
```

Notes:
- The current default in the app is `pyannote/speaker-diarization-3.1`.
- If you use the Hugging Face model ID, you must also set `HF_TOKEN`.
- For a fully local deployment, download the model once and point `DIARIZATION_MODEL_PATH` to the local folder.
