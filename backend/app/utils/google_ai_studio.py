"""Google AI Studio REST client for Gemini text, native image, Imagen, Veo video, and TTS audio."""

from __future__ import annotations

import base64
import io
import json
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.error
import urllib.request
import wave

from app.core.config import settings


AI_STUDIO_BASE = "https://generativelanguage.googleapis.com/v1beta"

GEMINI_ASPECT_MAP: Dict[str, str] = {
    "square": "1:1",
    "landscape": "3:2",
    "portrait": "2:3",
}

VEO_ASPECT_MAP: Dict[str, str] = {
    "landscape": "16:9",
    "square": "16:9",
    "portrait": "9:16",
}


class GoogleAIStudioError(RuntimeError):
    """Raised when a Google AI Studio request returns an API error."""


def has_google_ai_studio_key() -> bool:
    """Returns True when a non-placeholder GEMINI_API_KEY is configured."""
    key = (settings.GEMINI_API_KEY or "").strip()
    return bool(key and key not in ("your_gemini_api_key_here", "your_api_key_here"))


def _request_json(
    url: str,
    payload: Optional[Dict[str, Any]] = None,
    method: str = "POST",
    timeout: int = 90,
) -> Dict[str, Any]:
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key:
        raise GoogleAIStudioError("Google AI Studio GEMINI_API_KEY is not configured.")

    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            err_msg = json.loads(body).get("error", {}).get("message", body)
        except Exception:
            err_msg = body
        raise GoogleAIStudioError(f"Google AI Studio HTTP {exc.code}: {err_msg}") from exc


def generate_text(
    prompt: str,
    *,
    system_instruction: Optional[str] = None,
    response_mime_type: Optional[str] = None,
    temperature: float = 0.4,
    model: Optional[str] = None,
) -> str:
    """Generates text (or structured JSON) via Google AI Studio Gemini models."""
    candidates = [model or settings.GEMINI_TEXT_MODEL, "gemini-2.5-flash", "gemini-2.0-flash"]
    seen = []
    for m in candidates:
        if m and m not in seen:
            seen.append(m)

    last_exc: Optional[Exception] = None
    for m in seen:
        payload: Dict[str, Any] = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature},
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        if response_mime_type:
            payload["generationConfig"]["responseMimeType"] = response_mime_type

        try:
            res = _request_json(f"{AI_STUDIO_BASE}/models/{m}:generateContent", payload, timeout=60)
            parts = res.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            texts = [p.get("text", "") for p in parts if p.get("text")]
            out = "\n".join(texts).strip()
            if out:
                return out
        except Exception as exc:
            last_exc = exc

    raise GoogleAIStudioError(str(last_exc) if last_exc else "Gemini text generation returned empty output.")


def generate_image(
    prompt: str,
    *,
    aspect_ratio: str = "square",
    model: Optional[str] = None,
) -> Tuple[bytes, str]:
    """
    Generates an image via Google AI Studio Gemini image models (`generateContent`),
    returning (image_bytes, model_used).
    """
    gemini_ratio = GEMINI_ASPECT_MAP.get(aspect_ratio, "1:1")
    candidates = [
        model or settings.GEMINI_IMAGE_MODEL,
        "gemini-2.5-flash-image",
        "gemini-2.0-flash-preview-image-generation",
    ]
    seen = []
    for m in candidates:
        if m and m not in seen:
            seen.append(m)

    last_exc: Optional[Exception] = None
    for m in seen:
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
                "imageConfig": {"aspectRatio": gemini_ratio},
            },
        }
        try:
            res = _request_json(f"{AI_STUDIO_BASE}/models/{m}:generateContent", payload, timeout=90)
            parts = res.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            for part in parts:
                inline = part.get("inlineData") or part.get("inline_data")
                if isinstance(inline, dict) and inline.get("data"):
                    raw = base64.b64decode(inline["data"])
                    if len(raw) > 500:
                        return raw, m
        except Exception as exc:
            # Retry without imageConfig in case an older preview model rejects imageConfig
            if "imageConfig" in str(exc) or "Unknown name" in str(exc):
                try:
                    fallback_payload = {
                        "contents": [{"parts": [{"text": prompt}]}],
                        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
                    }
                    res = _request_json(f"{AI_STUDIO_BASE}/models/{m}:generateContent", fallback_payload, timeout=90)
                    parts = res.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    for part in parts:
                        inline = part.get("inlineData") or part.get("inline_data")
                        if isinstance(inline, dict) and inline.get("data"):
                            raw = base64.b64decode(inline["data"])
                            if len(raw) > 500:
                                return raw, m
                except Exception as inner_exc:
                    last_exc = inner_exc
                    continue
            last_exc = exc

    raise GoogleAIStudioError(str(last_exc) if last_exc else "Google AI Studio image generation failed.")


def generate_tts_wav(
    narration_text: str,
    *,
    voice_name: str = "Kore",
    model: Optional[str] = None,
) -> Tuple[bytes, str]:
    """
    Synthesizes spoken narration audio as standard RIFF WAV bytes using Google AI Studio TTS.
    """
    m = model or settings.GEMINI_TTS_MODEL or "gemini-2.5-flash-preview-tts"
    payload = {
        "contents": [{"parts": [{"text": f"Speak clearly, warmly, and at a natural teaching pace: {narration_text}"}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice_name},
                }
            },
        },
    }
    res = _request_json(f"{AI_STUDIO_BASE}/models/{m}:generateContent", payload, timeout=60)
    parts = res.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    for part in parts:
        inline = part.get("inlineData") or part.get("inline_data")
        if isinstance(inline, dict) and inline.get("data"):
            mime = str(inline.get("mimeType") or inline.get("mime_type") or "")
            raw = base64.b64decode(inline["data"])
            if raw.startswith(b"RIFF") or "wav" in mime.lower():
                return raw, f"Google AI Studio TTS ({m})"
            # Gemini TTS normally returns linear 16-bit PCM (audio/L16;codec=pcm;rate=24000)
            rate_match = re.search(r"rate=(\d+)", mime)
            sample_rate = int(rate_match.group(1)) if rate_match else 24000
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sample_rate)
                wf.writeframes(raw)
            return buf.getvalue(), f"Google AI Studio TTS ({m})"

    raise GoogleAIStudioError("Google AI Studio TTS returned no audio data.")


def generate_video_veo(
    prompt: str,
    *,
    aspect_ratio: str = "landscape",
    duration_seconds: int = 5,
    cancel_check: Optional[Callable[[], bool]] = None,
    progress_cb: Optional[Callable[[float], None]] = None,
    model: Optional[str] = None,
) -> Tuple[bytes, str]:
    """
    Generates an MP4 video via Google AI Studio Veo (`predictLongRunning`).
    Returns (mp4_bytes, model_used).
    """
    api_key = (settings.GEMINI_API_KEY or "").strip()
    if not api_key:
        raise GoogleAIStudioError("Google AI Studio GEMINI_API_KEY is not configured.")

    veo_ratio = VEO_ASPECT_MAP.get(aspect_ratio, "16:9")
    # Veo commonly accepts 4-8 seconds
    veo_dur = max(4, min(8, int(duration_seconds or 5)))
    candidates = [
        model or settings.GEMINI_VIDEO_MODEL,
        "veo-3.1-generate-preview",
        "veo-2.0-generate-001",
    ]
    seen: List[str] = []
    for m in candidates:
        if m and m not in seen:
            seen.append(m)

    last_exc: Optional[Exception] = None
    for m in seen:
        payload = {
            "instances": [{"prompt": prompt}],
            "parameters": {
                "sampleCount": 1,
                "aspectRatio": veo_ratio,
                "durationSeconds": veo_dur,
            },
        }
        try:
            op = _request_json(f"{AI_STUDIO_BASE}/models/{m}:predictLongRunning", payload, timeout=60)
            op_name = op.get("name")
            if not op_name:
                raise GoogleAIStudioError(f"Missing operation name from {m}")

            start = time.monotonic()
            while time.monotonic() - start < 240:
                if cancel_check and cancel_check():
                    raise RuntimeError("Cancelled by user.")
                time.sleep(4.0)
                st = _request_json(f"{AI_STUDIO_BASE}/{op_name}", payload=None, method="GET", timeout=30)
                if progress_cb:
                    progress_cb(min(0.88, 0.15 + (time.monotonic() - start) / 140.0))

                if st.get("done"):
                    if st.get("error"):
                        raise GoogleAIStudioError(str(st["error"]))
                    resp_obj = st.get("response", {})
                    gen_vid = resp_obj.get("generateVideoResponse", {})
                    samples = gen_vid.get("generatedSamples") or resp_obj.get("generatedVideos") or []
                    if not samples:
                        raise GoogleAIStudioError("Veo completed with no video samples.")
                    vid_info = samples[0].get("video", {})
                    uri = vid_info.get("uri")
                    if uri:
                        dl_req = urllib.request.Request(uri, headers={"x-goog-api-key": api_key}, method="GET")
                        with urllib.request.urlopen(dl_req, timeout=120) as dl_resp:
                            mp4_bytes = dl_resp.read()
                        if len(mp4_bytes) > 10000:
                            if progress_cb:
                                progress_cb(1.0)
                            return mp4_bytes, m
                    b64 = vid_info.get("bytesBase64Encoded")
                    if b64:
                        mp4_bytes = base64.b64decode(b64)
                        if progress_cb:
                            progress_cb(1.0)
                        return mp4_bytes, m
                    raise GoogleAIStudioError("Veo response lacked downloadable video URI or bytes.")
        except Exception as exc:
            last_exc = exc
            if "Cancelled by user" in str(exc):
                raise

    raise GoogleAIStudioError(str(last_exc) if last_exc else "Google AI Studio Veo generation failed.")
