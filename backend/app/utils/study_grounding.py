"""Extracts conceptual excerpts from uploaded study materials and grounds image/video prompts."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple

from app.quiz.conceptual_model import conceptual_model
from app.utils.google_ai_studio import generate_text, has_google_ai_studio_key
from app.utils.text_extractor import DocumentTextExtractor


WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9\-]{2,}")


def extract_study_context(
    selected_files: List[str],
    focus_prompt: str = "",
    max_chars: int = 11000,
) -> Tuple[str, List[str], str]:
    """
    Reads selected study files, strips slide/motto chrome via the trained ConceptualClassifier,
    prioritizes sections matching `focus_prompt`, and returns:
      (compiled_excerpt, source_filenames, fallback_topic_summary)
    """
    focus_tokens = set(WORD_RE.findall((focus_prompt or "").lower()))
    scored_chunks: List[Tuple[float, str, str]] = []
    source_names: List[str] = []

    for raw_path in selected_files or []:
        path = Path(raw_path)
        if not path.exists():
            continue
        source_names.append(path.name)
        sections = DocumentTextExtractor.extract_pages_or_sections(path, strip_chrome=True)
        for label, text in sections:
            clean_lines: List[str] = []
            for ln in text.splitlines():
                line = " ".join(ln.split()).strip()
                if len(line) < 20:
                    continue
                if conceptual_model.is_conceptual(line, threshold=0.28):
                    clean_lines.append(line)
            if not clean_lines:
                continue

            snippet = " ".join(clean_lines)
            snippet_tokens = set(WORD_RE.findall(snippet.lower()))
            overlap = len(focus_tokens & snippet_tokens) if focus_tokens else 0
            # Favor query-matched academic sections with substantive density
            score = overlap * 5.0 + min(len(snippet) / 300.0, 4.0)
            scored_chunks.append((score, f"[{path.name} — {label}]", snippet[:1400]))

    if not scored_chunks:
        return "", source_names, (focus_prompt or "Study Materials").strip()

    scored_chunks.sort(key=lambda x: x[0], reverse=True)
    chosen_parts: List[str] = []
    total_len = 0
    for _, tag, text in scored_chunks:
        entry = f"{tag}\n{text}"
        if total_len + len(entry) > max_chars and chosen_parts:
            break
        chosen_parts.append(entry)
        total_len += len(entry) + 2

    top_snippet = scored_chunks[0][2]
    raw_topic = top_snippet.split(".")[0].lstrip("●•▪-* ").strip()
    if len(raw_topic) > 120:
        raw_topic = raw_topic[:120].rsplit(" ", 1)[0].strip()
    fallback_topic = raw_topic
    return "\n\n".join(chosen_parts), source_names, fallback_topic


def ground_image_prompt(
    user_prompt: str,
    selected_files: List[str],
    style: str = "natural",
) -> Tuple[str, List[str], Optional[str]]:
    """
    Returns `(effective_visual_prompt, source_filenames, grounded_topic)`.
    When `selected_files` is non-empty, extracts relevant concepts and refines the image prompt
    via Google AI Studio Gemini (or deterministic local synthesis if Gemini isn't available).
    """
    clean_user = (user_prompt or "").strip()
    if not selected_files:
        return clean_user, [], None

    excerpt, source_names, fallback_topic = extract_study_context(selected_files, clean_user)
    if not excerpt:
        return clean_user or f"Educational diagram illustrating {', '.join(source_names) or 'study notes'}", source_names, fallback_topic

    if has_google_ai_studio_key():
        sys_inst = (
            "You transform university lecture notes and study documents into clear, concrete, visually "
            "grounded image generation prompts. Always respond in strict JSON with keys: "
            '"grounded_topic" (short 4-9 word topic title from the notes) and '
            '"visual_prompt" (one vivid, concrete, well-structured image prompt capturing the exact concept/architecture/process from the notes without buzzwords).'
        )
        req_text = (
            f"Requested visual style: {style}\n"
            f"User focus / prompt: {clean_user or '(None provided — pick the most illustrative central concept or architecture diagram from the study material)'}\n\n"
            f"Study Material Excerpts:\n{excerpt}\n\n"
            "Return JSON only."
        )
        try:
            raw_json = generate_text(req_text, system_instruction=sys_inst, response_mime_type="application/json")
            parsed = json.loads(raw_json)
            vprompt = str(parsed.get("visual_prompt") or "").strip()
            gtopic = str(parsed.get("grounded_topic") or fallback_topic).strip()
            if vprompt:
                return vprompt, source_names, gtopic
        except Exception as exc:
            print(f"[Notice] Gemini image grounding fallback: {exc}")

    # Deterministic fallback combining study excerpt + user focus
    core = fallback_topic or clean_user or "technical academic concept"
    if clean_user:
        prompt_out = (
            f"{clean_user}. Grounded in study concept: {core}. "
            "Clear visual educational composition, rich illustrative detail."
        )
    else:
        prompt_out = (
            f"Educational conceptual visualization illustrating: {core}. "
            "Structured scientific diagram and scene clarity."
        )
    return prompt_out, source_names, core


def ground_video_brief(
    user_prompt: str,
    audio_prompt: Optional[str],
    selected_files: List[str],
    include_audio: bool = True,
    duration_seconds: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Returns a grounded video brief dict:
      {
        "visual_prompt": str,
        "audio_prompt": str,
        "narration_script": Optional[str],
        "source_files": List[str],
        "grounded_topic": Optional[str],
      }
    """
    clean_user = (user_prompt or "").strip()
    clean_audio = (audio_prompt or "").strip()

    if not selected_files:
        return {
            "visual_prompt": clean_user,
            "audio_prompt": clean_audio or clean_user,
            "narration_script": None,
            "source_files": [],
            "grounded_topic": None,
        }

    excerpt, source_names, fallback_topic = extract_study_context(selected_files, clean_user)
    if not excerpt:
        fallback_p = clean_user or f"Visual educational explanation of {', '.join(source_names)}"
        return {
            "visual_prompt": fallback_p,
            "audio_prompt": clean_audio or fallback_p,
            "narration_script": fallback_p if include_audio else None,
            "source_files": source_names,
            "grounded_topic": fallback_topic,
        }

    if has_google_ai_studio_key():
        duration_guidance = (
            f"fitting ~{max(8, int(duration_seconds) * 3)} words for a {duration_seconds}s clip"
            if duration_seconds
            else "as 1-3 concise spoken sentences (around 18-38 words) clearly explaining the topic"
        )
        sys_inst = (
            "You create short, vivid educational explainer video briefs grounded directly in study documents. "
            "Respond strictly with JSON keys: "
            '"grounded_topic" (short 4-9 word topic title from notes), '
            '"visual_prompt" (cinematic visual description of the concept or mechanism from the notes), '
            '"audio_prompt" (ambient foley/soundscape matching the scene), and '
            f'"narration_script" (clear spoken explanation {duration_guidance}).'
        )
        req_text = (
            f"User video request: {clean_user or '(None provided — visualize the key concept from the study notes)'}\n"
            f"User audio preference: {clean_audio or '(Choose fitting sound & narration)'}\n\n"
            f"Study Material Excerpts:\n{excerpt}\n\n"
            "Return JSON only."
        )
        try:
            raw_json = generate_text(req_text, system_instruction=sys_inst, response_mime_type="application/json")
            parsed = json.loads(raw_json)
            vprompt = str(parsed.get("visual_prompt") or "").strip()
            aprompt = str(parsed.get("audio_prompt") or clean_audio or vprompt).strip()
            narration = str(parsed.get("narration_script") or "").strip()
            gtopic = str(parsed.get("grounded_topic") or fallback_topic).strip()
            if vprompt:
                return {
                    "visual_prompt": vprompt,
                    "audio_prompt": clean_audio or aprompt,
                    "narration_script": narration if include_audio and narration else None,
                    "source_files": source_names,
                    "grounded_topic": gtopic,
                }
        except Exception as exc:
            print(f"[Notice] Gemini video grounding fallback: {exc}")

    # Deterministic grounded fallback when GEMINI_API_KEY is absent/unavailable
    core = fallback_topic or clean_user
    vprompt = (
        f"{clean_user}. Visualizing study concept: {core}"
        if clean_user
        else f"Dynamic visual educational animation illustrating: {core}"
    )
    narration = f"Let's explore {core}." if include_audio else None
    return {
        "visual_prompt": vprompt,
        "audio_prompt": clean_audio or vprompt,
        "narration_script": narration,
        "source_files": source_names,
        "grounded_topic": core,
    }
