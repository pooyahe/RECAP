# Meeting Memo Generator Project

This project implements a simple meeting memo generator pipeline.  It is a demonstration of how you could structure a system that takes an audio recording of a meeting, transcribes it, performs speaker diarisation and then generates a structured meeting memo summarising the discussion.

Due to the lack of internet access and limited third‑party libraries available in this environment, the implementation uses simple heuristics to demonstrate the flow.  In a real application you would replace the stubbed components with calls to proper speech recognition (e.g. Whisper or other ASR models), speaker diarisation (e.g. pyannote) and large language models for summarisation (e.g. GPT‑4).

## Components

* `transcriber.py` – provides a `transcribe_audio` function.  In this demonstration it reads a plain text file containing a transcript instead of transcribing audio.
* `diarizer.py` – provides a `diarize_transcript` function that assigns speaker labels based on simple markers in the transcript.
* `summarizer.py` – provides a `generate_meeting_memo` function that produces a structured memo from the diarised transcript.  It extracts summaries, decisions, action items and next steps using pattern matching heuristics.
* `main.py` – a command‑line entry point that runs the full pipeline on a given input file and prints the resulting memo as JSON.
* `tests/test_pipeline.py` – a simple test that exercises the pipeline using a sample transcript file.

## Running the Pipeline

Install any missing Python dependencies (none are required beyond the standard library) and run the module via Python's `-m` flag.  Using the `-m` flag ensures that the package's relative imports resolve correctly:

```bash
python -m meeting_memo.main --input meeting_memo/tests/sample_transcript.txt --output memo.json
```

This will read the sample transcript, perform diarisation and summarisation and write the resulting memo to `memo.json`.  If you pass `--output -` the memo will be printed to standard output instead of writing to a file.

## Limitations

* **Transcription** – The `transcribe_audio` function is stubbed to read from a text file.  Replace it with a real speech recognition call in production.
* **Speaker diarisation** – The diarisation step uses simple speaker markers (e.g. `SPEAKER 1:`) found in the transcript.  Real diarisation requires a dedicated model.
* **Summarisation** – Summarisation is heuristic.  A true implementation would call a language model with a prompt designed to produce a structured memo.

Despite these limitations, the project demonstrates the overall architecture from live transcribing through diarisation to memo generation and is ready to be extended with more sophisticated components.