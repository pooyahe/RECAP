# Whisper Model Placement

Place the local Faster-Whisper model directory here:

```text
meeting_memo_realtime/models/whisper/small/
```

The server default points to this folder. RECAP will not download ASR models at runtime. If this folder is missing or incomplete, transcription is reported as unavailable instead of contacting a third-party model host.
