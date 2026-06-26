"""Meeting memo summarisation utilities.

This module contains a simple heuristic summariser that turns a diarised
transcript into a structured meeting memo.  The output includes a summary
paragraph, a list of decisions, a list of action items, any open
questions, and suggested next steps.

In a real application you would call a large language model to
intelligently summarise the transcript.  Here we rely on pattern
matching and simple rules to extract key information.
"""

import re
from typing import List, Dict, Any


def generate_summary(sentences: List[str], max_sentences: int = 2) -> str:
    """Generate a summary by selecting the first few non‑empty sentences.

    Parameters
    ----------
    sentences : list of str
        A list of sentences from the transcript.
    max_sentences : int
        The maximum number of sentences to include in the summary.

    Returns
    -------
    str
        A single string concatenating the selected sentences.
    """
    summary_sentences = []
    for sentence in sentences:
        s = sentence.strip()
        if not s:
            continue
        summary_sentences.append(s)
        if len(summary_sentences) >= max_sentences:
            break
    return " ".join(summary_sentences)


ACTION_ITEM_REGEX = re.compile(r"action\s*item(?:\s*for)?\s*([A-Za-z]+)?:?\s*(.+)", re.IGNORECASE)
DECISION_REGEX = re.compile(r"decision\s*:([^\.]+)", re.IGNORECASE)
NEXT_STEP_REGEX = re.compile(r"next\s*step[s]?\s*:?\s*(.+)", re.IGNORECASE)
QUESTION_REGEX = re.compile(r"\?\s*$")


def generate_meeting_memo(diarised: List[Dict[str, str]]) -> Dict[str, Any]:
    """Generate a structured meeting memo from diarised transcript lines.

    Parameters
    ----------
    diarised : list of dict
        Output from :func:`meeting_memo.diarizer.diarize_transcript`.  Each
        element should have keys ``speaker`` and ``utterance``.

    Returns
    -------
    dict
        A structured memo with keys: ``summary``, ``decisions``,
        ``action_items``, ``open_questions`` and ``next_steps``.
    """
    sentences = []
    decisions: List[str] = []
    action_items: List[Dict[str, Any]] = []
    open_questions: List[str] = []
    next_steps: List[str] = []

    for entry in diarised:
        utterance = entry["utterance"].strip()
        if not utterance:
            continue
        sentences.append(utterance)

        # Extract decisions
        dec_match = DECISION_REGEX.search(utterance)
        if dec_match:
            decision_text = dec_match.group(1).strip()
            decisions.append(decision_text)
            continue

        # Extract action items
        act_match = ACTION_ITEM_REGEX.search(utterance)
        if act_match:
            assignee = act_match.group(1)
            task_text = act_match.group(2).strip()
            item: Dict[str, Any] = {
                "task": task_text,
                "context": utterance,
                "due_date": None
            }
            if assignee:
                item["owner"] = assignee.strip().lower()
            # try to extract due date from the task text using a simple date pattern
            # Match dates like "March 15", "February 25th" or "June 5, 2024"
            date_match = re.search(r"\b(\w+\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?)\b", task_text)
            if date_match:
                item["due_date"] = date_match.group(1)
            action_items.append(item)
            continue

        # Extract next steps
        next_match = NEXT_STEP_REGEX.search(utterance)
        if next_match:
            next_text = next_match.group(1).strip()
            next_steps.append(next_text)
            continue

        # Collect open questions
        if QUESTION_REGEX.search(utterance):
            open_questions.append(utterance)

    summary = generate_summary(sentences, max_sentences=2)

    return {
        "summary": summary,
        "decisions": decisions,
        "action_items": action_items,
        "open_questions": open_questions,
        "next_steps": next_steps
    }