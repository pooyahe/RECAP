# LLM model placement

Place the memo-generation GGUF model file in this folder.

Expected filename:

```text
meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf
```

Then set (or keep the default):

```bash
SUMMARISER_MODEL_PATH=./meeting_memo_realtime/models/llm/mistral-7b-instruct-q4.gguf
```

Recommended model:
- Mistral 7B Instruct, 4-bit quantized GGUF

You can use a different GGUF filename if you also update `SUMMARISER_MODEL_PATH`.
