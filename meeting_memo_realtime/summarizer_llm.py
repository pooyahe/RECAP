"""Summarisation of meeting transcripts using a local LLM.

This module provides a wrapper around `llama-cpp-python` to run an
instruction‑tuned large language model (LLM) locally for summarising
meeting transcripts.  If the LLM cannot be loaded (e.g. model file
missing) or the dependency is not installed, the summariser falls back
to a heuristic rule‑based approach similar to the initial prototype.

The `Summarizer` class exposes a single method
``generate_memo(transcript, diarised_segments)`` which returns a
structured memo containing a summary, decisions, action items,
open questions and next steps.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Dict, List, Any, Optional

try:
    from llama_cpp import Llama  # type: ignore
except ImportError:  # pragma: no cover
    Llama = None  # type: ignore


# ---------------------------------------------------------------------------
# Prompt template (Markdown output)
# ---------------------------------------------------------------------------
_PROMPT_TEMPLATE = """You are a professional meeting analyst.

Your task is to summarize a meeting transcript into a clear, structured summary.
Only use information explicitly stated in the transcript. Do not invent or assume missing information.

### Goals

* Extract the most important information.
* Remove filler words, repetitions, and small talk.
* Keep the summary concise and factual.

### Output Format

**Meeting Overview**
Write 2-3 sentences describing the main goal and context of the meeting.

**Key Discussion Points**

* List the most important topics discussed.
* Each bullet should be one short sentence.

**Decisions Made**

* List decisions that participants clearly agreed upon.
* If no decisions were made, write: "None".

**Action Items**
For each action item include:

* Task
* Responsible person (if mentioned)
* Deadline (if mentioned)

Format:

* Task - Responsible: <name or "Not specified"> - Deadline: <date or "Not specified">

**Open Questions / Unresolved Issues**

* List unresolved topics or questions.

**Important Insights**

* Any risks, conclusions, or strategic insights mentioned.

### Guidelines

* Prefer bullet points over paragraphs.
* Merge repeated statements.
* Keep sentences short and factual.
* If information is missing write "Not specified".
* Do not include greetings or casual conversation.

### Transcript

{transcript}"""
# ---------------------------------------------------------------------------
# Brief prompt – executive summary style
# ---------------------------------------------------------------------------
_BRIEF_PROMPT_TEMPLATE = """You are a professional meeting analyst.

Your task is to produce a brief executive summary of a meeting transcript.
Only use information explicitly stated in the transcript. Do not invent or assume missing information.

### Output Format

**Executive Summary**
Write a concise 3–5 sentence overview of what was discussed and decided.

**Key Decisions**
* List only decisions that were clearly agreed upon (1–3 bullets max).
* If none, write: "None".

**Action Items**
* List the most critical action items only (max 5).
* Format: Task – Responsible: <name or "N/A"> – Deadline: <date or "N/A">

### Guidelines
* Be extremely concise – total output should be under 200 words.
* Skip any section that has no content rather than writing "None" (except Decisions).
* No filler, no greetings, no formatting beyond the sections above.

### Transcript

{transcript}"""

# ---------------------------------------------------------------------------
# Detailed prompt – comprehensive meeting minutes
# ---------------------------------------------------------------------------
_DETAILED_PROMPT_TEMPLATE = """You are a professional meeting analyst producing comprehensive meeting minutes.

Your task is to create thorough, detailed meeting minutes from the transcript below.
Only use information explicitly stated in the transcript. Do not invent or assume missing information.

### Output Format

**Meeting Overview**
Write a detailed paragraph (4–6 sentences) describing the purpose, context, attendees' roles, and overall outcome of the meeting.

**Agenda / Topics Covered**
* List every distinct topic discussed, in the order they appeared.
* For each topic, write 2–3 sentences summarising the discussion.

**Key Discussion Points**
* Provide detailed bullet points for all significant points raised.
* Include who said what when speaker information is available.
* Note any disagreements or alternative viewpoints.

**Decisions Made**
* List all decisions with full context (what was decided, why, any conditions).
* If no decisions were made, write: "None".

**Action Items**
For each action item include:
* Detailed task description
* Responsible person (if mentioned)
* Deadline (if mentioned)
* Dependencies or prerequisites (if any)

Format: Task – Responsible: <name or "Not specified"> – Deadline: <date or "Not specified">

**Open Questions / Unresolved Issues**
* List all unresolved topics, concerns, or questions.
* Include context for why they remain open.

**Risks & Concerns**
* Any risks, blockers, or concerns raised during the meeting.

**Important Insights & Strategic Notes**
* Conclusions, strategic observations, or forward-looking remarks.

**Next Steps**
* What needs to happen after this meeting, in order of priority.

### Guidelines
* Be thorough – capture all meaningful content.
* Use exact quotes when they add clarity (in quotation marks).
* Attribute statements to speakers when known.
* Prefer detailed bullets over vague summaries.
* Preserve nuance and context.

### Transcript

{transcript}"""

# Map detail level names to their templates
_DETAIL_LEVEL_TEMPLATES = {
    "brief": _BRIEF_PROMPT_TEMPLATE,
    "standard": _PROMPT_TEMPLATE,
    "detailed": _DETAILED_PROMPT_TEMPLATE,
}

_SYNTHESIS_PROMPT_TEMPLATE = """You are a professional meeting analyst.

You are given partial meeting summaries from consecutive chunks of the same meeting.
Combine them into one final, coherent meeting memo.
Only use information explicitly stated in the chunk summaries. Do not invent facts.

### Output Format

**Meeting Overview**
Write 2-3 sentences describing the main goal and outcome of the meeting.

**Key Discussion Points**

* List the most important topics discussed.
* Merge duplicates and keep the wording concise.

**Decisions Made**

* List clear decisions only.
* If none, write: "None".

**Action Items**
For each action item include:

* Task
* Responsible person (if mentioned)
* Deadline (if mentioned)

Format:

* Task - Responsible: <name or "Not specified"> - Deadline: <date or "Not specified">

**Open Questions / Unresolved Issues**

* List remaining open topics or questions.

**Important Insights**

* Any major risks, conclusions, or next steps.

### Partial Summaries

{partial_summaries}"""

# Rough chars-per-token estimate; conservative to avoid overflow
_CHARS_PER_TOKEN = 3.5
_PROMPT_RESERVED_TOKENS = 1100
_CHUNK_OVERLAP_CHARS = 400


class NoSummarizationModel(RuntimeError):
    """Raised when the LLM summarisation model is unavailable."""


class Summarizer:
    """Wrapper for local LLM summariser with heuristic fallback."""

    ACTION_ITEM_REGEX = re.compile(r"action\s*item(?:\s*for)?\s*([A-Za-z]+)?:?\s*(.+)", re.IGNORECASE)
    DECISION_REGEX = re.compile(r"decision\s*:([^\.]+)", re.IGNORECASE)
    NEXT_STEP_REGEX = re.compile(r"next\s*step[s]?\s*:?\s*(.+)", re.IGNORECASE)
    QUESTION_REGEX = re.compile(r"\?\s*$")
    HEADER_REGEX = re.compile(r"^\*\*(.+?)\*\*\s*$")

    logger = logging.getLogger(__name__)

    def __init__(self, model_path: Optional[str] = None, n_ctx: int = 4096) -> None:
        self.model_path = model_path
        self.n_ctx = n_ctx
        if model_path and Llama is not None:
            if not os.path.isfile(model_path):
                raise NoSummarizationModel(
                    f"LLM model file not found at: {model_path}. Place the quantised GGUF model here."
                )
            # Prefer GPU offload when available, then fall back to CPU.
            try:
                import torch  # type: ignore

                has_cuda = torch.cuda.is_available()
            except Exception:
                has_cuda = False

            if has_cuda:
                try:
                    self.llm = Llama(
                        model_path=model_path,
                        n_ctx=n_ctx,
                        n_gpu_layers=-1,
                        main_gpu=0,
                    )
                except Exception as e:
                    self.logger.warning("LLM GPU init failed, falling back to CPU: %s", e)
                    self.llm = Llama(model_path=model_path, n_ctx=n_ctx)
            else:
                self.llm = Llama(model_path=model_path, n_ctx=n_ctx)
        else:
            self.llm = None

    @staticmethod
    def get_prompt_presets() -> Dict[str, str]:
        """Return the built-in prompt templates keyed by detail level."""
        return dict(_DETAIL_LEVEL_TEMPLATES)

    def generate_memo(
        self,
        transcript: str,
        diarised_segments: Optional[List[Dict[str, Any]]] = None,
        detail_level: str = "standard",
        custom_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate a meeting memo from a transcript and optional diarisation.

        Args:
            detail_level: 'brief', 'standard', or 'detailed'
            custom_prompt: If provided, overrides the built-in template.
                           Must contain {transcript} placeholder.
        """
        # Resolve which prompt template to use
        if custom_prompt and "{transcript}" in custom_prompt:
            prompt_template = custom_prompt
        else:
            prompt_template = _DETAIL_LEVEL_TEMPLATES.get(detail_level, _PROMPT_TEMPLATE)

        # Adjust max_tokens for detail level
        max_tokens = {"brief": 600, "standard": 1200, "detailed": 2000}.get(detail_level, 1200)

        if self.llm is not None:
            try:
                return self._generate_llm_memo(transcript, prompt_template, max_tokens)
            except Exception as e:
                self.logger.warning("LLM memo generation failed, falling back to heuristics: %s", e)

        # Heuristic fallback
        if diarised_segments is None:
            diarised_segments = self._transcript_to_segments(transcript)
        return self._heuristic_memo(diarised_segments)

    def _generate_llm_memo(self, transcript: str, prompt_template: str = _PROMPT_TEMPLATE, max_tokens: int = 1200) -> Dict[str, Any]:
        """Generate a memo with single-pass or hierarchical LLM summarisation."""
        max_transcript_chars = self._max_transcript_chars()
        if len(transcript) <= max_transcript_chars:
            return self._generate_single_pass_memo(transcript, prompt_template, max_tokens)

        chunks = self._split_transcript_into_chunks(transcript, max_transcript_chars)
        self.logger.info(
            "Transcript too long for single-pass LLM summary (%d chars > %d chars). Using %d chunks.",
            len(transcript),
            max_transcript_chars,
            len(chunks),
        )

        partial_markdowns: List[str] = []
        partial_memos: List[Dict[str, Any]] = []
        for index, chunk in enumerate(chunks, start=1):
            chunk_memo = self._generate_single_pass_memo(chunk, prompt_template, max_tokens)
            partial_memos.append(chunk_memo)
            chunk_markdown = chunk_memo.get("memoMarkdown") or self._memo_to_markdown(chunk_memo)
            partial_markdowns.append(f"### Chunk {index}\n{chunk_markdown}")

        synthesis_input = "\n\n".join(partial_markdowns)
        if len(synthesis_input) <= max_transcript_chars:
            final_prompt = "[INST] " + _SYNTHESIS_PROMPT_TEMPLATE.replace(
                "{partial_summaries}", synthesis_input
            ) + " [/INST]"
            response = self.llm(
                final_prompt,
                max_tokens=max_tokens,
                temperature=0.15,
                stop=["[INST]", "</s>"],
            )
            raw_text = response["choices"][0]["text"].strip()
            if raw_text:
                memo = self._parse_markdown_sections(raw_text)
                memo["memoMarkdown"] = raw_text
                return memo

        self.logger.info("Falling back to deterministic merge for %d partial summaries.", len(partial_memos))
        return self._merge_partial_memos(partial_memos)

    def _generate_single_pass_memo(self, transcript: str, prompt_template: str = _PROMPT_TEMPLATE, max_tokens: int = 1200) -> Dict[str, Any]:
        """Generate a memo from a transcript that fits inside one LLM context window."""
        transcript_for_llm = transcript
        max_transcript_chars = self._max_transcript_chars()
        if len(transcript_for_llm) > max_transcript_chars:
            transcript_for_llm = self._trim_to_sentence_boundary(transcript_for_llm[:max_transcript_chars])
            transcript_for_llm += "\n\n[...transcript truncated due to length...]"

        prompt = "[INST] " + prompt_template.replace("{transcript}", transcript_for_llm) + " [/INST]"
        response = self.llm(
            prompt,
            max_tokens=max_tokens,
            temperature=0.15,
            stop=["[INST]", "</s>"],
        )
        raw_text = response["choices"][0]["text"].strip()
        if not raw_text:
            raise RuntimeError("LLM returned an empty memo response.")
        memo = self._parse_markdown_sections(raw_text)
        memo["memoMarkdown"] = raw_text
        return memo

    def _max_transcript_chars(self) -> int:
        transcript_token_budget = self.n_ctx - _PROMPT_RESERVED_TOKENS
        return int(transcript_token_budget * _CHARS_PER_TOKEN)

    def _split_transcript_into_chunks(self, transcript: str, max_transcript_chars: int) -> List[str]:
        """Split a long transcript into overlapping chunks near paragraph/sentence boundaries."""
        if len(transcript) <= max_transcript_chars:
            return [transcript]

        chunks: List[str] = []
        cursor = 0
        transcript_len = len(transcript)
        while cursor < transcript_len:
            target_end = min(cursor + max_transcript_chars, transcript_len)
            if target_end < transcript_len:
                split_at = self._find_split_boundary(transcript, cursor, target_end)
            else:
                split_at = transcript_len
            chunk = transcript[cursor:split_at].strip()
            if chunk:
                chunks.append(chunk)
            if split_at >= transcript_len:
                break
            cursor = max(split_at - _CHUNK_OVERLAP_CHARS, cursor + 1)
        return chunks

    @staticmethod
    def _find_split_boundary(text: str, start: int, preferred_end: int) -> int:
        """Find a natural split point near the preferred end position."""
        boundary_window_start = max(start, preferred_end - 1200)
        candidates = [
            text.rfind("\n\n", boundary_window_start, preferred_end),
            text.rfind("\n", boundary_window_start, preferred_end),
            text.rfind(". ", boundary_window_start, preferred_end),
            text.rfind("! ", boundary_window_start, preferred_end),
            text.rfind("? ", boundary_window_start, preferred_end),
        ]
        split_at = max(candidates)
        if split_at <= start:
            return preferred_end
        if text.startswith("\n\n", split_at):
            return split_at
        return split_at + 1

    @staticmethod
    def _trim_to_sentence_boundary(text: str) -> str:
        """Trim a text block to the last plausible sentence boundary."""
        last_period = max(text.rfind("."), text.rfind("!"), text.rfind("?"), text.rfind("\n"))
        if last_period > len(text) // 2:
            return text[: last_period + 1].strip()
        return text.strip()

    def _merge_partial_memos(self, memos: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Merge multiple partial memos into one deterministic combined memo."""
        summary_parts = [memo.get("summary", "").strip() for memo in memos if memo.get("summary")]
        merged_summary = " ".join(summary_parts[:4]).strip()

        decisions = self._dedupe_strings(
            item
            for memo in memos
            for item in memo.get("decisions", [])
        )
        open_questions = self._dedupe_strings(
            item
            for memo in memos
            for item in memo.get("open_questions", [])
        )
        next_steps = self._dedupe_strings(
            item
            for memo in memos
            for item in memo.get("next_steps", [])
        )
        key_points = self._dedupe_strings(
            item
            for memo in memos
            for item in memo.get("key_points", [])
        )
        action_items = self._dedupe_action_items(
            item
            for memo in memos
            for item in memo.get("action_items", [])
        )

        merged = {
            "summary": merged_summary,
            "decisions": decisions,
            "action_items": action_items,
            "open_questions": open_questions,
            "next_steps": next_steps,
            "key_points": key_points,
        }
        merged["memoMarkdown"] = self._memo_to_markdown(merged)
        return merged

    @staticmethod
    def _dedupe_strings(items: Any) -> List[str]:
        """Deduplicate textual items while preserving order."""
        seen: set[str] = set()
        deduped: List[str] = []
        for item in items:
            value = str(item).strip()
            if not value:
                continue
            key = re.sub(r"\s+", " ", value).casefold()
            if key in seen:
                continue
            seen.add(key)
            deduped.append(value)
        return deduped

    @staticmethod
    def _dedupe_action_items(items: Any) -> List[Dict[str, Any]]:
        """Deduplicate action items while preserving order."""
        seen: set[tuple[str, str, str]] = set()
        deduped: List[Dict[str, Any]] = []
        for item in items:
            task = str(item.get("task", "")).strip()
            owner = str(item.get("owner", "Not specified") or "Not specified").strip()
            due_date = str(item.get("due_date", "Not specified") or "Not specified").strip()
            if not task:
                continue
            key = (
                re.sub(r"\s+", " ", task).casefold(),
                re.sub(r"\s+", " ", owner).casefold(),
                re.sub(r"\s+", " ", due_date).casefold(),
            )
            if key in seen:
                continue
            seen.add(key)
            deduped.append({
                "task": task,
                "owner": owner,
                "due_date": due_date,
            })
        return deduped

    @staticmethod
    def _memo_to_markdown(memo: Dict[str, Any]) -> str:
        """Render a structured memo back to markdown for synthesis/fallback output."""
        summary = memo.get("summary") or "No summary available."
        key_points = memo.get("key_points") or []
        decisions = memo.get("decisions") or []
        action_items = memo.get("action_items") or []
        open_questions = memo.get("open_questions") or []
        next_steps = memo.get("next_steps") or []

        action_lines: List[str] = []
        for item in action_items:
            task = item.get("task") or "Not specified"
            owner = item.get("owner") or "Not specified"
            due = item.get("due_date") or "Not specified"
            action_lines.append(f"* {task} - Responsible: {owner} - Deadline: {due}")

        def render_list(items: List[str], fallback: str = "None") -> str:
            if not items:
                return f"* {fallback}"
            return "\n".join(f"* {entry}" for entry in items)

        return "\n\n".join([
            f"**Meeting Overview**\n{summary}",
            f"**Key Discussion Points**\n{render_list(key_points, 'Not specified')}",
            f"**Decisions Made**\n{render_list(decisions)}",
            f"**Action Items**\n{chr(10).join(action_lines) if action_lines else '* None'}",
            f"**Open Questions / Unresolved Issues**\n{render_list(open_questions)}",
            f"**Important Insights**\n{render_list(next_steps, 'Not specified')}",
        ])

    def _parse_markdown_sections(self, text: str) -> Dict[str, Any]:
        """Parse LLM Markdown output into structured memo fields."""
        section_map = {
            "meeting overview": "summary",
            "key discussion points": "key_points",
            "decisions made": "decisions",
            "action items": "action_items_raw",
            "open questions / unresolved issues": "open_questions",
            "open questions": "open_questions",
            "important insights": "next_steps",
        }
        sections: Dict[str, List[str]] = {}
        current_key: Optional[str] = None

        for line in text.splitlines():
            stripped = line.strip()
            header = self.HEADER_REGEX.match(stripped)
            if header:
                section_label = header.group(1).lower().strip()
                current_key = section_map.get(section_label)
                if current_key and current_key not in sections:
                    sections[current_key] = []
            elif current_key and stripped and stripped not in ("*", "-"):
                # Strip leading list markers
                content = re.sub(r"^[\*\-]\s+", "", stripped)
                if content:
                    sections.setdefault(current_key, []).append(content)

        # Build structured memo
        summary_lines = sections.get("summary", [])
        summary = " ".join(summary_lines)

        # Parse raw action item lines into structured objects
        action_items: List[Dict[str, Any]] = []
        for raw in sections.get("action_items_raw", []):
            item: Dict[str, Any] = {"task": raw, "owner": "Not specified", "due_date": "Not specified"}
            responsible_match = re.search(r"Responsible:\s*([^\-]+)", raw, re.IGNORECASE)
            deadline_match = re.search(r"Deadline:\s*(.+)", raw, re.IGNORECASE)
            if responsible_match:
                item["owner"] = responsible_match.group(1).strip()
                # Clean the owner name out of the task description
                item["task"] = re.sub(r"\s*-?\s*Responsible:.*", "", raw, flags=re.IGNORECASE).strip()
            if deadline_match:
                item["due_date"] = deadline_match.group(1).strip()
            action_items.append(item)

        return {
            "summary": summary,
            "decisions": sections.get("decisions", []),
            "action_items": action_items,
            "open_questions": sections.get("open_questions", []),
            "next_steps": sections.get("next_steps", []),
            "key_points": sections.get("key_points", []),
        }

    @staticmethod
    def _transcript_to_segments(transcript: str) -> List[Dict[str, Any]]:
        """Split a plain transcript into segments without diarisation."""
        segments: List[Dict[str, Any]] = []
        for line in transcript.splitlines():
            if not line.strip():
                continue
            segments.append({"text": line.strip()})
        return segments

    def _heuristic_memo(self, segments: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Heuristic summarisation similar to the prototype."""
        sentences: List[str] = []
        decisions: List[str] = []
        action_items: List[Dict[str, Any]] = []
        open_questions: List[str] = []
        next_steps: List[str] = []
        for seg in segments:
            utterance = seg.get("text", "").strip()
            if not utterance:
                continue
            sentences.append(utterance)
            # Decision extraction
            m = self.DECISION_REGEX.search(utterance)
            if m:
                decisions.append(m.group(1).strip())
                continue
            # Action items
            m = self.ACTION_ITEM_REGEX.search(utterance)
            if m:
                assignee = m.group(1)
                task_text = m.group(2).strip()
                item: Dict[str, Any] = {
                    "task": task_text,
                    "context": utterance,
                    "due_date": None,
                }
                if assignee:
                    item["owner"] = assignee.strip().lower()
                # Extract due date (month day, optional suffix and year)
                date_match = re.search(r"\b(\w+\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?)\b", task_text)
                if date_match:
                    item["due_date"] = date_match.group(1)
                action_items.append(item)
                continue
            # Next steps
            m = self.NEXT_STEP_REGEX.search(utterance)
            if m:
                next_steps.append(m.group(1).strip())
                continue
            # Open questions
            if self.QUESTION_REGEX.search(utterance):
                open_questions.append(utterance)
        summary = self._generate_summary(sentences)
        return {
            "summary": summary,
            "decisions": decisions,
            "action_items": action_items,
            "open_questions": open_questions,
            "next_steps": next_steps,
        }

    @staticmethod
    def _generate_summary(sentences: List[str], max_sentences: int = 2) -> str:
        """Generate a naive summary by concatenating the first few sentences."""
        selected = [s.strip() for s in sentences if s.strip()][: max_sentences]
        return " ".join(selected)