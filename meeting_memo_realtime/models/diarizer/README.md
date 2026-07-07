# Diarization Model Placement

Place local pyannote diarization model files here:

```text
meeting_memo_realtime/models/diarizer/model/
```

RECAP only uses local files/cache for diarization. It does not use an `HF_TOKEN` and does not contact Hugging Face at runtime. If no local diarization model is available, the app falls back to local heuristic speaker labels.
