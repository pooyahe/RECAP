"""FastAPI server for the realtime meeting memo assistant.

This server exposes endpoints for processing single audio files and for
streaming audio in realtime.  It uses local models for ASR,
diarisation and summarisation.  Models are loaded at startup and reused
for subsequent requests.  If models are missing, the corresponding
components fall back to simple heuristics.

The streaming API is provided as a skeleton.  A complete
implementation would buffer incoming audio chunks, perform VAD and
incremental transcription, and return provisional results during the
session.  For brevity, the streaming endpoints here return
"Not implemented".
"""

from __future__ import annotations

import asyncio
import json
import os
import threading
import uuid
from pathlib import Path
from typing import Dict, Any, List

from fastapi import FastAPI, UploadFile, File, HTTPException, Request, Form
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .transcriber_whisper import WhisperTranscriber, ModelNotAvailableError
from .diarizer_pyannote import Diarizer, NoDiarizationModel
from .summarizer_llm import Summarizer, NoSummarizationModel


app = FastAPI(title="RECAP – Real-time Extraction of Conversation And Points")

# Setup static files and templates
ROOT = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
templates = Jinja2Templates(directory=str(ROOT / "templates"))

# Global instances for reuse.  They are initialised on first request.
transcriber: WhisperTranscriber | None = None
diarizer: Diarizer | None = None
summarizer: Summarizer | None = None

import time as _time

# Active transcription counter used for the UI load indicator.
# A single in-process counter is correct because the GPU server runs with a
# single worker (see start scripts / systemd unit).  The previous
# multiprocessing.Value gave each worker its own copy, so /api/load only
# reflected whichever worker happened to answer the poll.
_active_lock = threading.Lock()
_active_transcriptions = 0

# Serialise GPU-bound inference (Whisper / pyannote / LLM) so concurrent
# requests queue instead of thrashing a single GPU and degrading latency for
# everyone.  Tune with MAX_CONCURRENT_GPU_JOBS.
_GPU_SEMAPHORE = asyncio.Semaphore(int(os.getenv("MAX_CONCURRENT_GPU_JOBS", "1")))


def _inc_active() -> None:
    global _active_transcriptions
    with _active_lock:
        _active_transcriptions += 1


def _dec_active() -> None:
    global _active_transcriptions
    with _active_lock:
        _active_transcriptions = max(0, _active_transcriptions - 1)


def _get_active() -> int:
    with _active_lock:
        return _active_transcriptions

# Configuration: set paths to your local models here.  You can also set
# these as environment variables for flexibility.
WHISPER_MODEL_PATH = os.getenv("WHISPER_MODEL_PATH", "guillaumekln/faster-whisper-small")
DIARIZATION_MODEL_PATH = os.getenv("DIARIZATION_MODEL_PATH", "pyannote/speaker-diarization-3.1")
SUMMARISER_MODEL_PATH = os.getenv(
    "SUMMARISER_MODEL_PATH",
    # Resolve relative to this package so the path is correct regardless of the
    # process working directory (avoids CWD-dependent path mismatches).
    str(ROOT / "models" / "llm" / "mistral-7b-instruct-q4.gguf"),
)

# Verify TLS certificates when talking to Confluence.  Defaults to on; set
# CONFLUENCE_VERIFY_SSL=false only for internal hosts with self-signed certs.
CONFLUENCE_VERIFY_SSL = os.getenv("CONFLUENCE_VERIFY_SSL", "true").strip().lower() not in {
    "0", "false", "no", "off",
}


def _format_time(seconds: float | int | None) -> str:
    if seconds is None:
        return "00:00"
    total = max(0, int(round(float(seconds))))
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _render_transcript(
    segments: List[Dict[str, Any]],
    include_timestamps: bool,
    include_speakers: bool,
) -> str:
    if not segments:
        return ""
    lines: List[str] = []
    for seg in segments:
        parts: List[str] = []
        if include_timestamps:
            parts.append(f"[{_format_time(seg.get('start'))} - {_format_time(seg.get('end'))}]")
        if include_speakers and seg.get("speaker"):
            parts.append(f"{seg.get('speaker')}:")
        text = str(seg.get("text", "")).strip()
        if text:
            parts.append(text)
        line = " ".join(parts).strip()
        if line:
            lines.append(line)
    return "\n".join(lines)


def _infer_audio_format(upload: UploadFile) -> str | None:
    """Infer container/codec format hint for decoders from UploadFile metadata."""
    # Try content type first
    if upload.content_type:
        ctype = upload.content_type.lower().split(";")[0].strip()
        # e.g. audio/webm, audio/ogg, audio/wav, audio/x-wav
        if "/" in ctype:
            subtype = ctype.split("/", 1)[1]
            subtype = subtype.replace("x-", "")
            # Normalize common aliases
            if subtype in {"wav", "wave"}:
                return "wav"
            if subtype in {"mpeg", "mp3"}:
                return "mp3"
            if subtype in {"ogg", "opus", "webm", "flac", "m4a", "mp4"}:
                return subtype
    # Fallback to filename extension
    if upload.filename:
        ext = Path(upload.filename).suffix.lower().lstrip(".")
        if ext in {"wav", "wave"}:
            return "wav"
        if ext in {"mp3", "ogg", "opus", "webm", "flac", "m4a", "mp4"}:
            return ext
    return None


def _to_markdown_list(items: List[str]) -> str:
    if not items:
        return "- None"
    return "\n".join(f"- {item}" for item in items)


def _action_items_to_markdown(items: List[Dict[str, Any]]) -> str:
    if not items:
        return "- None"
    lines: List[str] = []
    for item in items:
        owner = item.get("owner") or "unassigned"
        task = item.get("task") or "(no task provided)"
        due = item.get("due_date")
        due_suffix = f" (due: {due})" if due else ""
        lines.append(f"- **{owner}**: {task}{due_suffix}")
    return "\n".join(lines)


def memo_to_markdown(memo: Dict[str, Any]) -> str:
    summary = memo.get("summary") or ""
    decisions = memo.get("decisions") or []
    action_items = memo.get("action_items") or []
    open_questions = memo.get("open_questions") or []
    next_steps = memo.get("next_steps") or []

    return "\n\n".join([
        "# RECAP Memo",
        f"## Summary\n{summary or 'No summary available.'}",
        f"## Decisions\n{_to_markdown_list(decisions)}",
        f"## Action Items\n{_action_items_to_markdown(action_items)}",
        f"## Open Questions\n{_to_markdown_list(open_questions)}",
        f"## Next Steps\n{_to_markdown_list(next_steps)}",
    ])


def get_transcriber() -> WhisperTranscriber | None:
    global transcriber
    if transcriber is None:
        try:
            transcriber = WhisperTranscriber(WHISPER_MODEL_PATH)
        except ModelNotAvailableError:
            transcriber = None
    return transcriber


def get_diarizer() -> Diarizer:
    global diarizer
    if diarizer is None:
        # Try to load Pyannote model; if it fails, fall back to heuristics
        try:
            diarizer = Diarizer(DIARIZATION_MODEL_PATH)
        except NoDiarizationModel:
            diarizer = Diarizer()  # heuristic mode
    return diarizer


def get_summarizer() -> Summarizer:
    global summarizer
    if summarizer is None:
        try:
            summarizer = Summarizer(SUMMARISER_MODEL_PATH, n_ctx=4096)
        except NoSummarizationModel:
            summarizer = Summarizer()  # heuristic mode
    return summarizer


@app.on_event("startup")
async def preload_models() -> None:
    """Pre-load Whisper and diarizer at startup so the first request is fast."""
    await asyncio.to_thread(get_transcriber)
    print("[STARTUP] Pre-loading diarizer pipeline...", flush=True)
    await asyncio.to_thread(get_diarizer)
    print("[STARTUP] Diarizer ready.", flush=True)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    """Serve the main UI page."""
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/impressum", response_class=HTMLResponse)
def impressum(request: Request):
    """Serve legal notice / compliance information page."""
    return templates.TemplateResponse("impressum.html", {"request": request})


@app.get("/datenschutz", response_class=HTMLResponse)
def datenschutz(request: Request):
    """Serve privacy policy page."""
    return templates.TemplateResponse("datenschutz.html", {"request": request})


@app.get("/api/health")
def health():
    """Health check endpoint."""
    return {
        "ok": True,
        "app": app.title,
        "models": {
            "whisper": WHISPER_MODEL_PATH,
            "diarizer": DIARIZATION_MODEL_PATH,
            "llm": SUMMARISER_MODEL_PATH
        }
    }


@app.get("/api/load")
def server_load():
    """Return the number of active transcription jobs."""
    return {"active": _get_active()}


@app.get("/api/meeting-types")
def get_meeting_types():
    """Return available meeting types."""
    types = [
        {"id": "general",      "name_en": "General Meeting",       "name_de": "Allgemeines Meeting"},
        {"id": "standup",      "name_en": "Stand-up / Daily",       "name_de": "Stand-up / Daily"},
        {"id": "planning",     "name_en": "Planning / Sprint",      "name_de": "Planung / Sprint"},
        {"id": "review",       "name_en": "Review / Retrospective", "name_de": "Review / Retrospektive"},
        {"id": "interview",    "name_en": "Interview",              "name_de": "Interview"},
        {"id": "presentation", "name_en": "Presentation",           "name_de": "Präsentation"},
        {"id": "training",     "name_en": "Training Session",       "name_de": "Schulung"},
        {"id": "1on1",         "name_en": "1-on-1 Meeting",         "name_de": "Einzelgespräch"},
    ]
    # Also include value/label for backwards compat
    for t in types:
        t["value"] = t["id"]
        t["label"] = t["name_en"]
    return {"meeting_types": types}


@app.post("/api/transcribe")
async def transcribe_audio(
    audio: UploadFile = File(..., alias="audio"),
    title: str = Form(None),
    language: str = Form(None),
    meetingType: str = Form(None),
    diarize: str = Form(None),
    includeTimestamps: str = Form(None),
    mergeTurns: str = Form(None),
    turnGapSeconds: str = Form(None)
) -> JSONResponse:
    """Transcribe an audio file and return segments with timestamps."""
    _inc_active()
    try:
        return await _do_transcribe(
            audio,
            title,
            language,
            meetingType,
            diarize,
            includeTimestamps,
            mergeTurns,
            turnGapSeconds,
        )
    finally:
        _dec_active()


async def _do_transcribe(
    audio: UploadFile,
    title: str | None,
    language: str | None,
    meetingType: str | None,
    diarize: str | None,
    includeTimestamps: str | None,
    mergeTurns: str | None,
    turnGapSeconds: str | None,
) -> JSONResponse:
    """Inner transcription logic."""
    audio_bytes = await audio.read()
    audio_format = _infer_audio_format(audio)
    upload_kb = round(len(audio_bytes) / 1024, 1)
    
    # Transcribe
    transcriber_instance = get_transcriber()
    if transcriber_instance is None:
        raise HTTPException(status_code=500, detail="ASR model not available.")
    
    # Handle language parameter - if empty or "auto", let Whisper detect it
    whisper_language = None if (not language or language == "" or language == "auto") else language
    
    async with _GPU_SEMAPHORE:
        transcription = await asyncio.to_thread(
            transcriber_instance.transcribe_bytes, audio_bytes, language=whisper_language
        )
    
    # Diagnostics: log what we received and decoded
    transcript_text = transcription.get("text", "").strip()
    segments = transcription.get("segments", [])
    total_duration = sum(seg.get("end", 0) - seg.get("start", 0) for seg in segments) if segments else 0
    detected_lang = transcription.get("language", "?")
    print(f"[TRANSCRIBE] upload={upload_kb}KB format={audio_format} duration={total_duration:.1f}s lang={detected_lang} text_len={len(transcript_text)} segments={len(segments)}", flush=True)

    # Get detected language from Whisper
    detected_language = transcription.get("language", "unknown")
    language_prob = transcription.get("language_probability", 0.0)
    
    diarize_requested = diarize == "1"
    include_timestamps_requested = includeTimestamps == "1"

    segments = [dict(seg) for seg in transcription["segments"]]
    diarised_segments = segments
    diarization_used = False
    diarization_error = None

    # Diarise only if requested
    if diarize_requested:
        diarizer_instance = get_diarizer()
        has_pyannote_pipeline = getattr(diarizer_instance, "pipeline", None) is not None
        print(f"[DIARIZE] requested=True pipeline={has_pyannote_pipeline} segments={len(segments)} audio_kb={round(len(audio_bytes)/1024,1)}", flush=True)
        try:
            if has_pyannote_pipeline:
                t0 = _time.perf_counter()
                async with _GPU_SEMAPHORE:
                    diarised_segments = await asyncio.to_thread(
                        diarizer_instance.diarize_audio_segments,
                        audio_bytes,
                        segments,
                        audio_format,
                    )
                elapsed = _time.perf_counter() - t0
                diarization_used = True
                speakers = set(s.get("speaker", "?") for s in diarised_segments)
                print(f"[DIARIZE] OK speakers={speakers} elapsed={elapsed:.2f}s", flush=True)
            else:
                diarised_segments = diarizer_instance.diarize_segments(segments)
                diarization_used = False
                diarization_error = "Pyannote diarization model unavailable; returned heuristic speaker labels."
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"[DIARIZE] FAILED: {type(e).__name__}: {e}", flush=True)
            diarised_segments = diarizer_instance.diarize_segments(segments)
            diarization_used = False
            diarization_error = f"Pyannote diarization failed; used heuristic speaker labels. ({e})"

    transcript_for_ui = _render_transcript(
        diarised_segments,
        include_timestamps=include_timestamps_requested,
        include_speakers=diarize_requested,
    )
    
    return JSONResponse(content={
        "transcript": transcript_for_ui or transcription["text"],
        "text": transcription["text"],  # Keep for backwards compatibility (plain text)
        "raw_transcript": transcription["text"],
        "segments": diarised_segments,
        "language": detected_language,
        "language_probability": round(language_prob * 100, 1) if language_prob else None,
        "meetingId": str(uuid.uuid4()),
        "timestamps": {
            "requested": include_timestamps_requested,
            "used": include_timestamps_requested,
        },
        "diarization": {
            "requested": diarize_requested,
            "used": diarization_used,
            "error": diarization_error,
        }
    })


@app.post("/api/diarize")
async def diarize_existing_segments(
    audio: UploadFile = File(..., alias="audio"),
    segments: str = Form(...),
) -> JSONResponse:
    """Assign speaker labels to already-transcribed segments.

    Runs the diarization pipeline a single time over the full recording and
    aligns it with the supplied Whisper segments.  This lets the realtime
    client stream transcription cheaply (no diarization per tick) and request
    speaker labels only once, at the end of the meeting, without paying to
    re-transcribe the whole recording.
    """
    _inc_active()
    try:
        try:
            provided_segments = json.loads(segments) if segments else []
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=422, detail=f"Invalid 'segments' JSON: {exc}")
        if not isinstance(provided_segments, list):
            raise HTTPException(status_code=422, detail="'segments' must be a JSON array.")

        audio_bytes = await audio.read()
        audio_format = _infer_audio_format(audio)
        diarizer_instance = get_diarizer()
        has_pipeline = getattr(diarizer_instance, "pipeline", None) is not None

        used = False
        error: str | None = None
        if has_pipeline and audio_bytes:
            try:
                t0 = _time.perf_counter()
                async with _GPU_SEMAPHORE:
                    diarised = await asyncio.to_thread(
                        diarizer_instance.diarize_audio_segments,
                        audio_bytes,
                        provided_segments,
                        audio_format,
                    )
                used = True
                print(
                    f"[DIARIZE] final-pass segments={len(provided_segments)} "
                    f"elapsed={_time.perf_counter() - t0:.2f}s",
                    flush=True,
                )
            except Exception as exc:  # pragma: no cover - defensive
                import traceback
                traceback.print_exc()
                diarised = diarizer_instance.diarize_segments(provided_segments)
                error = f"Diarization failed; returned heuristic labels. ({exc})"
        else:
            diarised = diarizer_instance.diarize_segments(provided_segments)
            error = None if has_pipeline else "Pyannote model unavailable; heuristic labels."

        return JSONResponse(content={
            "segments": diarised,
            "diarization": {"used": used, "error": error},
        })
    finally:
        _dec_active()


@app.get("/api/memo-presets")
def get_memo_presets():
    """Return the built-in prompt templates for each detail level."""
    from .summarizer_llm import Summarizer as _S
    presets = _S.get_prompt_presets()
    return {
        "presets": {k: v for k, v in presets.items()},
        "levels": ["brief", "standard", "detailed"],
    }


@app.post("/api/memo")
async def generate_memo(
    audio: UploadFile | None = File(None, alias="audio"),
    title: str = Form("Meeting"),
    attendees: str = Form(""),
    meetingType: str = Form("general"),
    language: str = Form(None),
    diarize: str = Form(None),
    transcript: str = Form(None),
    detailLevel: str = Form("standard"),
    customPrompt: str = Form(None),
) -> JSONResponse:
    """Generate a meeting memo from audio or an existing transcript."""
    diarised_segments: List[Dict[str, Any]] | None = None
    transcript_text = (transcript or "").strip()

    if audio is not None:
        audio_bytes = await audio.read()
        audio_format = _infer_audio_format(audio)
        # Transcribe
        transcriber_instance = get_transcriber()
        if transcriber_instance is None:
            raise HTTPException(status_code=500, detail="ASR model not available.")
        # Handle language parameter - if empty or "auto", let Whisper detect it
        whisper_language = None if (not language or language == "" or language == "auto") else language
        async with _GPU_SEMAPHORE:
            transcription = await asyncio.to_thread(
                transcriber_instance.transcribe_bytes, audio_bytes, language=whisper_language
            )
        transcript_text = transcription["text"]
        # Diarise (audio-aware when requested)
        diarizer_instance = get_diarizer()
        if diarize == "1":
            try:
                async with _GPU_SEMAPHORE:
                    diarised_segments = await asyncio.to_thread(
                        diarizer_instance.diarize_audio_segments,
                        audio_bytes,
                        transcription["segments"],
                        audio_format,
                    )
            except Exception:
                diarised_segments = diarizer_instance.diarize_segments(transcription["segments"])
        else:
            diarised_segments = transcription["segments"]

    if not transcript_text:
        raise HTTPException(status_code=422, detail="Provide either 'audio' or non-empty 'transcript'.")

    # Summarise (blocking LLM call – run in thread pool to avoid blocking event loop)
    summariser_instance = get_summarizer()
    custom_prompt_str = (customPrompt or "").strip() or None
    async with _GPU_SEMAPHORE:
        memo = await asyncio.to_thread(
            summariser_instance.generate_memo,
            transcript_text,
            diarised_segments,
            detailLevel or "standard",
            custom_prompt_str,
        )
    
    # Add meeting metadata
    memo["title"] = title
    memo["attendees"] = attendees
    memo["meeting_type"] = meetingType
    memo["transcript"] = transcript_text
    memo["segments"] = diarised_segments or []
    # Preserve LLM-generated Markdown if the summariser already produced it;
    # only fall back to the heuristic formatter when it did not.
    if not memo.get("memoMarkdown"):
        memo["memoMarkdown"] = memo_to_markdown(memo)

    return JSONResponse(content=memo)


@app.post("/api/export/confluence")
async def export_to_confluence(
    request: Request,
) -> JSONResponse:
    """Export the meeting transcript and memo to a Confluence page.

    Expects JSON body with:
        - title: Page title
        - space_key: Confluence space key
        - transcript: The transcript text
        - memo_markdown: The generated memo in Markdown
        - parent_id: (optional) Parent page ID
        - confluence_token: User's Confluence PAT
        - screenshots: (optional) list of base64-encoded screenshot images
    """
    import httpx

    body = await request.json()
    title = body.get("title", "Meeting Memo")
    space_key = body.get("space_key", "").strip()
    transcript = body.get("transcript", "").strip()
    memo_markdown = body.get("memo_markdown", "").strip()
    parent_id = body.get("parent_id", "").strip()
    confluence_token = body.get("confluence_token", "").strip()
    screenshots = body.get("screenshots", []) or []

    if not space_key:
        raise HTTPException(status_code=422, detail="Confluence space key is required.")
    if not confluence_token:
        raise HTTPException(status_code=422, detail="Confluence PAT is required.")
    if not transcript and not memo_markdown:
        raise HTTPException(status_code=422, detail="Nothing to export – provide transcript or memo.")

    CONFLUENCE_BASE = os.getenv("CONFLUENCE_BASE_URL", "https://confluence.cc.bmwgroup.net")

    def _markdown_to_confluence_storage(md: str) -> str:
        """Minimal Markdown → Confluence Storage Format converter."""
        import re as _re
        lines = md.split("\n")
        html_parts: list[str] = []
        in_list = False
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("# "):
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
                html_parts.append(f"<h1>{stripped[2:]}</h1>")
            elif stripped.startswith("## "):
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
                html_parts.append(f"<h2>{stripped[3:]}</h2>")
            elif stripped.startswith("### "):
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
                html_parts.append(f"<h3>{stripped[4:]}</h3>")
            elif stripped.startswith("- ") or stripped.startswith("* "):
                if not in_list:
                    html_parts.append("<ul>")
                    in_list = True
                item = stripped[2:]
                item = _re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", item)
                html_parts.append(f"<li>{item}</li>")
            elif stripped == "":
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
            else:
                if in_list:
                    html_parts.append("</ul>")
                    in_list = False
                text = _re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", stripped)
                html_parts.append(f"<p>{text}</p>")
        if in_list:
            html_parts.append("</ul>")
        return "\n".join(html_parts)

    def _build_confluence_page_body(transcript_text: str, memo_md: str, screenshot_filenames: list[str]) -> str:
        memo_html = _markdown_to_confluence_storage(memo_md) if memo_md else "<p><em>No memo generated.</em></p>"
        transcript_html = "<ac:structured-macro ac:name=\"expand\"><ac:parameter ac:name=\"title\">Full Transcript</ac:parameter><ac:rich-text-body><pre>" + transcript_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") + "</pre></ac:rich-text-body></ac:structured-macro>"
        screenshots_html = ""
        if screenshot_filenames:
            imgs = "".join(f'<ac:image><ri:attachment ri:filename="{fn}" /></ac:image>' for fn in screenshot_filenames)
            screenshots_html = f"<h2>Screen Captures</h2>{imgs}"
        return f"{memo_html}\n{transcript_html}\n{screenshots_html}"

    async def _create_confluence_page(base_url: str, space: str, page_title: str, body_storage: str, parent: str | None, token: str) -> dict:
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        payload: dict = {
            "type": "page",
            "title": page_title,
            "space": {"key": space},
            "body": {
                "storage": {
                    "value": body_storage,
                    "representation": "storage",
                }
            },
        }
        if parent:
            payload["ancestors"] = [{"id": parent}]
        api_url = f"{base_url}/rest/api/content"
        async with httpx.AsyncClient(verify=CONFLUENCE_VERIFY_SSL, timeout=30) as client:
            resp = await client.post(api_url, json=payload, headers=headers)
        if resp.status_code == 401:
            return {"error": "Authentication failed (HTTP 401). Your PAT may have expired — regenerate it in Confluence.", "status": 401}
        if resp.status_code >= 400:
            return {"error": f"Confluence API returned HTTP {resp.status_code}: {resp.text[:500]}", "status": resp.status_code}
        return resp.json()

    async def _attach_screenshots_to_page(base_url: str, page_id: str, screenshots_b64: list, token: str) -> list[str]:
        import base64
        filenames: list[str] = []
        headers = {"Authorization": f"Bearer {token}", "X-Atlassian-Token": "nocheck"}
        api_url = f"{base_url}/rest/api/content/{page_id}/child/attachment"
        async with httpx.AsyncClient(verify=CONFLUENCE_VERIFY_SSL, timeout=60) as client:
            for idx, b64 in enumerate(screenshots_b64):
                img_bytes = base64.b64decode(b64.split(",")[-1] if "," in b64 else b64)
                fname = f"screenshot_{idx+1}.png"
                files = {"file": (fname, img_bytes, "image/png")}
                resp = await client.post(api_url, headers=headers, files=files)
                if resp.status_code < 300:
                    filenames.append(fname)
        return filenames

    try:
        # If we have screenshots, first create page without them, then attach + update
        screenshot_filenames: list[str] = []
        initial_body = _build_confluence_page_body(transcript, memo_markdown, [])
        result = await _create_confluence_page(CONFLUENCE_BASE, space_key, title, initial_body, parent_id or None, confluence_token)
        if "error" in result:
            status_code = result.get("status", 502)
            if status_code == 401:
                raise HTTPException(status_code=401, detail=result["error"])
            raise HTTPException(status_code=502, detail=result["error"])

        page_id = result.get("id", "")
        page_url = f"{CONFLUENCE_BASE}/pages/viewpage.action?pageId={page_id}" if page_id else ""

        # Attach screenshots and update page body
        if screenshots and page_id:
            screenshot_filenames = await _attach_screenshots_to_page(CONFLUENCE_BASE, page_id, screenshots, confluence_token)
            if screenshot_filenames:
                updated_body = _build_confluence_page_body(transcript, memo_markdown, screenshot_filenames)
                headers = {"Authorization": f"Bearer {confluence_token}", "Content-Type": "application/json"}
                update_payload = {
                    "id": page_id,
                    "type": "page",
                    "title": title,
                    "space": {"key": space_key},
                    "body": {"storage": {"value": updated_body, "representation": "storage"}},
                    "version": {"number": 2},
                }
                async with httpx.AsyncClient(verify=CONFLUENCE_VERIFY_SSL, timeout=30) as client:
                    await client.put(f"{CONFLUENCE_BASE}/rest/api/content/{page_id}", json=update_payload, headers=headers)

        return JSONResponse(content={
            "ok": True,
            "page_id": page_id,
            "url": page_url,
            "screenshots_attached": len(screenshot_filenames),
        })
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Confluence export failed: {e}")


@app.post("/process/file")
async def process_file(file: UploadFile = File(...)) -> JSONResponse:
    """Process a single audio file and return a meeting memo as JSON."""
    with _active_transcriptions.get_lock():
        _active_transcriptions.value += 1
    try:
        return await _do_process_file(file)
    finally:
        with _active_transcriptions.get_lock():
            _active_transcriptions.value = max(0, _active_transcriptions.value - 1)


async def _do_process_file(file: UploadFile) -> JSONResponse:
    """Inner file-processing logic."""
    audio_bytes = await file.read()
    # Transcribe
    transcriber_instance = get_transcriber()
    if transcriber_instance is None:
        raise HTTPException(status_code=500, detail="ASR model not available. Please download Whisper model.")
    async with _GPU_SEMAPHORE:
        transcription = await asyncio.to_thread(
            transcriber_instance.transcribe_bytes, audio_bytes
        )
    # Diarise
    diarizer_instance = get_diarizer()
    diarised_segments = diarizer_instance.diarize_segments(transcription["segments"])
    # Summarise
    summariser_instance = get_summarizer()
    async with _GPU_SEMAPHORE:
        memo = await asyncio.to_thread(
            summariser_instance.generate_memo, transcription["text"], diarised_segments
        )
    return JSONResponse(content=memo)


@app.post("/stream/start")
async def stream_start() -> JSONResponse:
    """Start a new streaming session.  Returns a session ID."""
    # Create a unique session ID
    session_id = str(uuid.uuid4())
    return JSONResponse(content={"session_id": session_id})


@app.post("/stream/chunk/{session_id}")
async def stream_chunk(session_id: str, chunk: Dict[str, Any]) -> JSONResponse:
    """Receive an audio chunk for a streaming session.

    The `chunk` body should be a JSON object with a base64‑encoded
    ``audio`` field.  This endpoint is currently a stub and returns
    a not‑implemented message.
    """
    # You would decode the base64 audio and append it to a buffer for the
    # given session.  For now we simply return a stub.
    return JSONResponse(content={"detail": "Streaming endpoint not implemented in this demo."})


@app.get("/stream/status/{session_id}")
async def stream_status(session_id: str) -> JSONResponse:
    """Return provisional transcript and memo for a streaming session.

    This endpoint is a stub in this demonstration and returns a
    placeholder message.
    """
    return JSONResponse(content={"detail": "Streaming status not implemented in this demo."})


@app.post("/stream/finish/{session_id}")
async def stream_finish(session_id: str) -> JSONResponse:
    """Finish a streaming session and return the final memo.

    This endpoint is a stub in this demonstration and returns a
    placeholder message.
    """
    return JSONResponse(content={"detail": "Streaming finish not implemented in this demo."})