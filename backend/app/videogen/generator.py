"""Prompt-to-Video + Synchronized AI Audio generation using Hugging Face ZeroGPU Spaces."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import random
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from app.core.config import settings
from app.models.schemas import GeneratedVideoRecord, VideoGenerationJobStatus
from app.utils.google_ai_studio import (
    generate_video_veo as gemini_generate_video_veo,
    has_google_ai_studio_key,
)
from app.utils.gradio_space import (
    SpaceCancelledError,
    SpaceQuotaError,
    call_gradio_space_sse,
    download_gradio_file,
    make_gradio_file_data,
    upload_to_gradio_space,
)
from app.utils.study_grounding import ground_video_brief
from app.videogen.fallback_renderer import mux_audio_onto_mp4, render_fallback_video


LTX_25_SPACE = "https://lightricks-ltx-2-5.hf.space"
LTX_VIDEO_SPACE = "https://lightricks-ltx-video-distilled.hf.space"
FLUX_SCHNELL_SPACE = "https://black-forest-labs-flux-1-schnell.hf.space"
WAN_FAST_SPACE = "https://multimodalart-wan2-1-fast.hf.space"
MMAUDIO_SPACE = "https://hkchengrex-mmaudio.hf.space"

DEFAULT_NEGATIVE_PROMPT = (
    "worst quality, blurry, jittery, distorted faces, warped limbs, watermark, "
    "text overlay, static freeze, low resolution, artifacts"
)
DEFAULT_AUDIO_NEGATIVE_PROMPT = "music noise distortion harsh clipping silence"

ASPECT_DIMENSIONS: Dict[str, Tuple[int, int]] = {
    "landscape": (704, 512),
    "square": (512, 512),
    "portrait": (512, 704),
}


class PromptVideoGenerator:
    """
    Generates MP4 videos from text prompts with optional synchronized AI audio.

    Stage 1 renders silent video using Lightricks LTX-Video-Distilled (with FLUX.1-schnell +
    Wan2.1-Fast as fallback). Stage 2 synthesizes and muxes synchronized audio directly into
    the MP4 via MMAudio so no local ffmpeg installation is required.
    """

    _jobs: Dict[str, Dict[str, Any]] = {}
    _jobs_lock = threading.Lock()

    @classmethod
    def start_job(
        cls,
        prompt: str = "",
        audio_prompt: Optional[str] = None,
        include_audio: bool = True,
        aspect_ratio: str = "landscape",
        duration_seconds: Optional[int] = None,
        negative_prompt: Optional[str] = None,
        audio_negative_prompt: Optional[str] = None,
        seed: Optional[str] = None,
        selected_files: Optional[List[str]] = None,
    ) -> VideoGenerationJobStatus:
        """Creates an async video generation job and launches its worker thread."""
        clean_prompt = (prompt or "").strip()
        clean_files = [f for f in (selected_files or []) if str(f).strip()]
        if not clean_prompt and not clean_files:
            raise ValueError("Please enter a video prompt or select study material files.")

        clean_audio_prompt = (audio_prompt or "").strip()
        resolved_duration = max(2, min(15, int(duration_seconds))) if duration_seconds else 5
        ratio = aspect_ratio if aspect_ratio in ASPECT_DIMENSIONS else "landscape"

        job_id = f"vidjob_{uuid.uuid4().hex[:12]}"
        created_ts = time.monotonic()

        with cls._jobs_lock:
            cls._jobs[job_id] = {
                "job_id": job_id,
                "status": "queued",
                "progress_percent": 3,
                "stage_label": "Analyzing linked study materials..." if clean_files else "Queued for AI video generation...",
                "created_ts": created_ts,
                "elapsed_seconds": 0.0,
                "cancelled": False,
                "result": None,
                "error": None,
            }

        worker = threading.Thread(
            target=cls._execute_pipeline,
            kwargs={
                "job_id": job_id,
                "prompt": clean_prompt,
                "audio_prompt": clean_audio_prompt,
                "include_audio": bool(include_audio),
                "aspect_ratio": ratio,
                "duration_seconds": resolved_duration,
                "negative_prompt": (negative_prompt or "").strip() or DEFAULT_NEGATIVE_PROMPT,
                "audio_negative_prompt": (
                    (audio_negative_prompt or "").strip() or DEFAULT_AUDIO_NEGATIVE_PROMPT
                ),
                "seed": cls._parse_seed(seed),
                "selected_files": clean_files,
            },
            daemon=True,
        )
        worker.start()
        return cls.get_job_status(job_id)

    @classmethod
    def get_job_status(cls, job_id: str) -> Optional[VideoGenerationJobStatus]:
        """Returns the live status of a video generation job."""
        with cls._jobs_lock:
            job = cls._jobs.get(job_id)
            if not job:
                return None

            elapsed = job["elapsed_seconds"]
            if job["status"] not in ("completed", "failed", "cancelled"):
                elapsed = round(time.monotonic() - job["created_ts"], 1)

            return VideoGenerationJobStatus(
                job_id=job["job_id"],
                status=job["status"],
                progress_percent=job["progress_percent"],
                stage_label=job["stage_label"],
                elapsed_seconds=elapsed,
                result=job["result"],
                error=job["error"],
            )

    @classmethod
    def cancel_job(cls, job_id: str) -> bool:
        """Marks an active video job as cancelled."""
        with cls._jobs_lock:
            job = cls._jobs.get(job_id)
            if not job:
                return False
            if job["status"] in ("completed", "failed", "cancelled"):
                return True
            job["cancelled"] = True
            job["status"] = "cancelled"
            job["stage_label"] = "Cancelled by user"
            job["elapsed_seconds"] = round(time.monotonic() - job["created_ts"], 1)
            return True

    @classmethod
    def _is_cancelled(cls, job_id: str) -> bool:
        with cls._jobs_lock:
            job = cls._jobs.get(job_id)
            return bool(job and job.get("cancelled"))

    @classmethod
    def _update_job(
        cls,
        job_id: str,
        *,
        status: Optional[str] = None,
        progress_percent: Optional[int] = None,
        stage_label: Optional[str] = None,
        result: Optional[GeneratedVideoRecord] = None,
        error: Optional[str] = None,
    ) -> None:
        with cls._jobs_lock:
            job = cls._jobs.get(job_id)
            if not job:
                return
            if job.get("cancelled") and status != "cancelled":
                return
            if status is not None:
                job["status"] = status
            if progress_percent is not None:
                # Never regress progress bar once forward motion starts unless completed
                job["progress_percent"] = max(job["progress_percent"], min(100, int(progress_percent)))
            if stage_label is not None:
                job["stage_label"] = stage_label
            if result is not None:
                job["result"] = result
            if error is not None:
                job["error"] = error
            job["elapsed_seconds"] = round(time.monotonic() - job["created_ts"], 1)

    @classmethod
    def _parse_seed(cls, seed: Optional[str]) -> Optional[int]:
        if seed is None or not str(seed).strip():
            return None
        try:
            parsed = int(str(seed).strip())
            return max(0, parsed)
        except ValueError:
            return None

    @staticmethod
    def _has_audio_stream(mp4_bytes: bytes) -> bool:
        """Returns True when an MP4 buffer contains an AAC/sound track atom."""
        return b"mp4a" in mp4_bytes or b"soun" in mp4_bytes

    @classmethod
    def _execute_pipeline(
        cls,
        *,
        job_id: str,
        prompt: str,
        audio_prompt: str,
        include_audio: bool,
        aspect_ratio: str,
        duration_seconds: int,
        negative_prompt: str,
        audio_negative_prompt: str,
        seed: Optional[int],
        selected_files: Optional[List[str]] = None,
    ) -> None:
        start_ts = time.monotonic()
        width, height = ASPECT_DIMENSIONS[aspect_ratio]
        hf_token = settings.HUGGINGFACE_API_KEY
        note_parts: List[str] = []

        try:
            final_mp4: Optional[bytes] = None
            has_audio = False
            video_model = "LTX-Video-Distilled"
            audio_model: Optional[str] = None
            used_seed = seed
            zerogpu_quota_hit = False

            source_filenames: List[str] = []
            grounded_topic: Optional[str] = None
            narration_script: Optional[str] = None

            if selected_files:
                cls._update_job(
                    job_id,
                    status="rendering_video",
                    progress_percent=6,
                    stage_label="Extracting concepts from linked study materials...",
                )
            brief = ground_video_brief(
                prompt,
                audio_prompt,
                selected_files or [],
                include_audio=include_audio,
                duration_seconds=duration_seconds,
            )
            visual_prompt = brief["visual_prompt"]
            resolved_audio_prompt = brief["audio_prompt"]
            narration_script = brief["narration_script"]
            source_filenames = brief["source_files"]
            grounded_topic = brief["grounded_topic"]

            # Tier 0: Google AI Studio Veo (if configured)
            if has_google_ai_studio_key():
                cls._update_job(
                    job_id,
                    status="rendering_video",
                    progress_percent=12,
                    stage_label="Generating video via Google AI Studio (Veo)...",
                )

                def veo_progress_cb(frac: float) -> None:
                    pct = 12 + int(frac * (88 - 12))
                    cls._update_job(job_id, progress_percent=pct)

                try:
                    veo_mp4, veo_model = gemini_generate_video_veo(
                        prompt=visual_prompt,
                        aspect_ratio=aspect_ratio,
                        duration_seconds=duration_seconds,
                        cancel_check=lambda: cls._is_cancelled(job_id),
                        progress_cb=veo_progress_cb,
                    )
                    video_model = f"Google AI Studio ({veo_model})"
                    if cls._has_audio_stream(veo_mp4) and not narration_script:
                        final_mp4 = veo_mp4
                        has_audio = True
                        audio_model = f"{veo_model} Native Audio"
                    elif include_audio:
                        cls._update_job(
                            job_id,
                            status="synthesizing_audio",
                            progress_percent=84,
                            stage_label="Synthesizing study narration & synchronized audio...",
                        )
                        final_mp4, audio_model = mux_audio_onto_mp4(
                            silent_mp4=veo_mp4,
                            prompt=visual_prompt,
                            audio_prompt=resolved_audio_prompt,
                            duration_seconds=duration_seconds,
                            seed=used_seed,
                            narration_script=narration_script,
                        )
                        has_audio = True
                    else:
                        final_mp4 = veo_mp4
                except Exception as veo_exc:
                    if "Cancelled by user" in str(veo_exc) or cls._is_cancelled(job_id):
                        raise SpaceCancelledError("Cancelled by user.")
                    note_parts.append(
                        f"Google AI Studio Veo skipped ({veo_exc}); using Gemini-grounded fallback renderer."
                    )

            # Tier 1 (with audio): Native single-pass audio+video synthesis (LTX-2.5).
            if final_mp4 is None and include_audio and not narration_script:
                cls._update_job(
                    job_id,
                    status="rendering_video",
                    progress_percent=14,
                    stage_label="Generating synchronized video & audio via LTX-2.5...",
                )

                def native_progress_cb(frac: float) -> None:
                    pct = 14 + int(frac * (92 - 14))
                    cls._update_job(job_id, progress_percent=pct)

                try:
                    native_mp4, used_seed = cls._generate_ltx25_audio_video(
                        prompt=visual_prompt,
                        audio_prompt=resolved_audio_prompt,
                        width=width,
                        height=height,
                        duration_seconds=duration_seconds,
                        seed=seed,
                        hf_token=hf_token,
                        cancel_check=lambda: cls._is_cancelled(job_id),
                        progress_cb=native_progress_cb,
                    )
                    if cls._has_audio_stream(native_mp4):
                        final_mp4 = native_mp4
                        has_audio = True
                        video_model = "LTX-2.5"
                        audio_model = "LTX-2.5 Synchronized Audio"
                    else:
                        note_parts.append(
                            "Primary audio-video pass had no audio track; attaching audio via MMAudio."
                        )
                        cls._update_job(
                            job_id,
                            status="synthesizing_audio",
                            progress_percent=66,
                            stage_label="Stage 2/2: Attaching synchronized audio via MMAudio...",
                        )
                        final_mp4, has_audio, audio_model = cls._try_attach_audio(
                            job_id=job_id,
                            silent_mp4=native_mp4,
                            prompt=visual_prompt,
                            audio_prompt=resolved_audio_prompt,
                            audio_negative_prompt=audio_negative_prompt,
                            duration_seconds=duration_seconds,
                            seed=used_seed,
                            hf_token=hf_token,
                            note_parts=note_parts,
                            narration_script=narration_script,
                        )
                        video_model = "LTX-2.5"
                except SpaceCancelledError:
                    raise
                except SpaceQuotaError:
                    zerogpu_quota_hit = True
                    note_parts.append(
                        "Hugging Face ZeroGPU free quota reached; rendered via Studio Motion & Audio Engine."
                    )
                except Exception as native_exc:
                    if cls._is_cancelled(job_id):
                        raise SpaceCancelledError("Cancelled by user.")
                    note_parts.append(
                        f"LTX-2.5 audio-video unavailable ({native_exc}); trying secondary video pipeline."
                    )

            # Tier 2 (ZeroGPU Two-Stage): Silent render + Audio synthesis (skip when quota exhausted or study narration requested).
            if final_mp4 is None and not zerogpu_quota_hit and not (has_google_ai_studio_key() and selected_files):
                cls._update_job(
                    job_id,
                    status="rendering_video",
                    progress_percent=16,
                    stage_label="Stage 1/2: Generating video frames via LTX-Video-Distilled..."
                    if include_audio
                    else "Generating video frames via LTX-Video-Distilled...",
                )

                def video_progress_cb(frac: float) -> None:
                    target_max = 62 if include_audio else 92
                    pct = 16 + int(frac * (target_max - 16))
                    cls._update_job(job_id, progress_percent=pct)

                try:
                    silent_mp4, video_model, used_seed = cls._render_stage1_video(
                        job_id=job_id,
                        prompt=visual_prompt,
                        negative_prompt=negative_prompt,
                        width=width,
                        height=height,
                        duration_seconds=duration_seconds,
                        seed=seed,
                        hf_token=hf_token,
                        progress_cb=video_progress_cb,
                        note_parts=note_parts,
                    )
                    if cls._is_cancelled(job_id):
                        raise SpaceCancelledError("Cancelled by user.")

                    final_mp4 = silent_mp4
                    if include_audio:
                        cls._update_job(
                            job_id,
                            status="synthesizing_audio",
                            progress_percent=66,
                            stage_label="Stage 2/2: Synthesizing synchronized audio track...",
                        )
                        final_mp4, has_audio, audio_model = cls._try_attach_audio(
                            job_id=job_id,
                            silent_mp4=silent_mp4,
                            prompt=visual_prompt,
                            audio_prompt=resolved_audio_prompt,
                            audio_negative_prompt=audio_negative_prompt,
                            duration_seconds=duration_seconds,
                            seed=used_seed,
                            hf_token=hf_token,
                            note_parts=note_parts,
                            narration_script=narration_script,
                        )
                except SpaceCancelledError:
                    raise
                except SpaceQuotaError:
                    note_parts.append(
                        "Hugging Face ZeroGPU free quota reached; rendered via Studio Motion & Audio Engine."
                    )
                except Exception as stage1_exc:
                    if cls._is_cancelled(job_id):
                        raise SpaceCancelledError("Cancelled by user.")
                    note_parts.append(
                        f"ZeroGPU video Spaces unavailable ({stage1_exc}); rendered via Studio Motion & Audio Engine."
                    )

            # Tier 3 (Google AI Studio / AI Horde Keyframes + Motion + TTS/Soundscape Audio)
            if final_mp4 is None:
                def fallback_progress(pct: int, label: str) -> None:
                    stage = "synthesizing_audio" if pct >= 68 and include_audio else "rendering_video"
                    cls._update_job(job_id, status=stage, progress_percent=pct, stage_label=label)

                final_mp4, has_audio, video_model, audio_model, used_seed = render_fallback_video(
                    prompt=visual_prompt,
                    audio_prompt=resolved_audio_prompt,
                    include_audio=include_audio,
                    width=width,
                    height=height,
                    duration_seconds=duration_seconds,
                    seed=seed,
                    is_cancelled=lambda: cls._is_cancelled(job_id),
                    progress_cb=fallback_progress,
                    narration_script=narration_script,
                    aspect_ratio=aspect_ratio,
                )

            if cls._is_cancelled(job_id):
                raise SpaceCancelledError("Cancelled by user.")

            cls._update_job(
                job_id,
                status="finalizing",
                progress_percent=96,
                stage_label="Saving MP4 & updating gallery...",
            )

            video_id = f"vid_{uuid.uuid4().hex[:12]}"
            filename = f"{video_id}.mp4"
            video_path = settings.GENERATED_VIDEOS_DIR / filename
            video_path.write_bytes(final_mp4)

            total_seconds = round(time.monotonic() - start_ts, 2)
            record = GeneratedVideoRecord(
                video_id=video_id,
                prompt=visual_prompt,
                audio_prompt=resolved_audio_prompt if include_audio else None,
                has_audio=has_audio,
                duration_seconds=duration_seconds,
                aspect_ratio=aspect_ratio,
                width=width,
                height=height,
                video_model=video_model,
                audio_model=audio_model,
                seed=str(used_seed) if used_seed is not None else None,
                video_url=f"/api/videos/file/{filename}",
                filename=filename,
                generation_seconds=total_seconds,
                note=" ".join(note_parts) if note_parts else None,
                source_files=source_filenames,
                grounded_topic=grounded_topic,
                narration_script=narration_script,
                created_at=datetime.now(timezone.utc).isoformat(),
            )

            meta_path = settings.GENERATED_VIDEOS_DIR / f"{video_id}.json"
            meta_path.write_text(record.model_dump_json(indent=2), encoding="utf-8")

            cls._update_job(
                job_id,
                status="completed",
                progress_percent=100,
                stage_label="Video ready",
                result=record,
            )

        except SpaceCancelledError:
            cls.cancel_job(job_id)
        except Exception as exc:
            cls._update_job(
                job_id,
                status="failed",
                stage_label="Video generation failed",
                error=str(exc),
            )

    @classmethod
    def _try_attach_audio(
        cls,
        *,
        job_id: str,
        silent_mp4: bytes,
        prompt: str,
        audio_prompt: str,
        audio_negative_prompt: str,
        duration_seconds: int,
        seed: Optional[int],
        hf_token: Optional[str],
        note_parts: List[str],
        narration_script: Optional[str] = None,
    ) -> Tuple[bytes, bool, Optional[str]]:
        """Attempts Stage 2 MMAudio synthesis, falling back to TTS / procedural DSP audio muxing."""
        def audio_progress_cb(frac: float) -> None:
            pct = 66 + int(frac * (93 - 66))
            cls._update_job(job_id, progress_percent=pct)

        if not narration_script:
            try:
                muxed_mp4 = cls._attach_mmaudio(
                    video_bytes=silent_mp4,
                    audio_prompt=audio_prompt,
                    audio_negative_prompt=audio_negative_prompt,
                    duration_seconds=duration_seconds,
                    hf_token=hf_token,
                    cancel_check=lambda: cls._is_cancelled(job_id),
                    progress_cb=audio_progress_cb,
                )
                if cls._has_audio_stream(muxed_mp4):
                    return muxed_mp4, True, "MMAudio (44.1kHz)"
                note_parts.append("MMAudio output lacked audio track; attached synchronized procedural audio instead.")
            except SpaceCancelledError:
                raise
            except Exception as exc:
                note_parts.append(f"MMAudio unavailable ({exc}); attached synchronized procedural soundscape instead.")

        try:
            fallback_mp4, dsp_label = mux_audio_onto_mp4(
                silent_mp4=silent_mp4,
                prompt=prompt,
                audio_prompt=audio_prompt,
                duration_seconds=duration_seconds,
                seed=seed,
                narration_script=narration_script,
            )
            return fallback_mp4, True, dsp_label
        except Exception as mux_exc:
            note_parts.append(f"Audio muxing failed: {mux_exc}")
            return silent_mp4, False, None

    @classmethod
    def _generate_ltx25_audio_video(
        cls,
        *,
        prompt: str,
        audio_prompt: str,
        width: int,
        height: int,
        duration_seconds: int,
        seed: Optional[int],
        hf_token: Optional[str],
        cancel_check: Callable[[], bool],
        progress_cb: Callable[[float], None],
    ) -> Tuple[bytes, Optional[int]]:
        """Generates native synchronized video + audio via Lightricks LTX-2.5."""
        randomize_seed = seed is None
        seed_val = seed if seed is not None else random.randint(0, 2**31 - 1)
        combined_prompt = (
            f"{prompt}. Synchronized sound effects and ambient audio: {audio_prompt}"
            if audio_prompt and audio_prompt.strip() and audio_prompt.strip() != prompt.strip()
            else prompt
        )
        payload = [
            combined_prompt,
            None,
            height,
            width,
            float(duration_seconds),
            seed_val,
            "conv",
            False,
            randomize_seed,
            False,
        ]
        result = call_gradio_space_sse(
            LTX_25_SPACE,
            "run",
            payload,
            hf_token=hf_token,
            timeout=240,
            cancel_check=cancel_check,
            progress_cb=progress_cb,
        )
        video_bytes = download_gradio_file(LTX_25_SPACE, result[0], hf_token=hf_token)
        out_seed = result[2] if len(result) > 2 and isinstance(result[2], int) else seed_val
        return video_bytes, out_seed

    @classmethod
    def _render_stage1_video(
        cls,
        *,
        job_id: str,
        prompt: str,
        negative_prompt: str,
        width: int,
        height: int,
        duration_seconds: int,
        seed: Optional[int],
        hf_token: Optional[str],
        progress_cb: Callable[[float], None],
        note_parts: List[str],
    ) -> Tuple[bytes, str, Optional[int]]:
        """Tries LTX-Video-Distilled first, falling back to FLUX.1-schnell + Wan2.1-Fast."""
        try:
            return cls._generate_ltx_video(
                prompt=prompt,
                negative_prompt=negative_prompt,
                width=width,
                height=height,
                duration_seconds=duration_seconds,
                seed=seed,
                hf_token=hf_token,
                cancel_check=lambda: cls._is_cancelled(job_id),
                progress_cb=progress_cb,
            )
        except SpaceCancelledError:
            raise
        except Exception as primary_exc:
            if cls._is_cancelled(job_id):
                raise SpaceCancelledError("Cancelled by user.")
            note_parts.append(
                f"Primary video engine unavailable ({primary_exc}); rendered via FLUX + Wan2.1-Fast."
            )
            cls._update_job(
                job_id,
                stage_label="Stage 1/2: Switching to Wan2.1-Fast video engine...",
            )
            return cls._generate_flux_then_wan_video(
                prompt=prompt,
                negative_prompt=negative_prompt,
                width=width,
                height=height,
                duration_seconds=duration_seconds,
                seed=seed,
                hf_token=hf_token,
                cancel_check=lambda: cls._is_cancelled(job_id),
                progress_cb=progress_cb,
            )

    @classmethod
    def _generate_ltx_video(
        cls,
        *,
        prompt: str,
        negative_prompt: str,
        width: int,
        height: int,
        duration_seconds: int,
        seed: Optional[int],
        hf_token: Optional[str],
        cancel_check: Callable[[], bool],
        progress_cb: Callable[[float], None],
    ) -> Tuple[bytes, str, Optional[int]]:
        """Generates a silent MP4 directly from text using LTX-Video-Distilled."""
        randomize_seed = seed is None
        seed_val = seed if seed is not None else random.randint(0, 2**31 - 1)
        payload = [
            prompt,
            negative_prompt,
            None,
            None,
            height,
            width,
            "text-to-video",
            float(duration_seconds),
            9,
            seed_val,
            randomize_seed,
            1.0,
            True,
        ]
        result = call_gradio_space_sse(
            LTX_VIDEO_SPACE,
            "text_to_video",
            payload,
            hf_token=hf_token,
            timeout=240,
            cancel_check=cancel_check,
            progress_cb=progress_cb,
        )
        video_bytes = download_gradio_file(LTX_VIDEO_SPACE, result[0], hf_token=hf_token)
        out_seed = result[1] if len(result) > 1 and isinstance(result[1], int) else seed_val
        return video_bytes, "LTX-Video-Distilled", out_seed

    @classmethod
    def _generate_flux_then_wan_video(
        cls,
        *,
        prompt: str,
        negative_prompt: str,
        width: int,
        height: int,
        duration_seconds: int,
        seed: Optional[int],
        hf_token: Optional[str],
        cancel_check: Callable[[], bool],
        progress_cb: Callable[[float], None],
    ) -> Tuple[bytes, str, Optional[int]]:
        """Generates a keyframe with FLUX.1-schnell and animates it with Wan2.1-Fast."""
        randomize_seed = seed is None
        seed_val = seed if seed is not None else random.randint(0, 2**31 - 1)

        flux_result = call_gradio_space_sse(
            FLUX_SCHNELL_SPACE,
            "infer",
            [prompt, seed_val, randomize_seed, width, height, 4],
            hf_token=hf_token,
            timeout=150,
            cancel_check=cancel_check,
            progress_cb=lambda f: progress_cb(0.05 + f * 0.30),
        )
        keyframe_bytes = download_gradio_file(FLUX_SCHNELL_SPACE, flux_result[0], hf_token=hf_token)
        uploaded_img_path = upload_to_gradio_space(
            WAN_FAST_SPACE,
            keyframe_bytes,
            "keyframe.webp",
            "image/webp",
            hf_token=hf_token,
        )

        wan_payload = [
            make_gradio_file_data(
                WAN_FAST_SPACE,
                uploaded_img_path,
                "keyframe.webp",
                len(keyframe_bytes),
                "image/webp",
            ),
            prompt,
            height,
            width,
            negative_prompt,
            float(duration_seconds),
            1.0,
            4,
            seed_val,
            randomize_seed,
        ]
        wan_result = call_gradio_space_sse(
            WAN_FAST_SPACE,
            "generate_video",
            wan_payload,
            hf_token=hf_token,
            timeout=240,
            cancel_check=cancel_check,
            progress_cb=lambda f: progress_cb(0.38 + f * 0.62),
        )
        video_bytes = download_gradio_file(WAN_FAST_SPACE, wan_result[0], hf_token=hf_token)
        out_seed = wan_result[1] if len(wan_result) > 1 and isinstance(wan_result[1], int) else seed_val
        return video_bytes, "FLUX.1-schnell + Wan2.1-Fast", out_seed

    @classmethod
    def _attach_mmaudio(
        cls,
        *,
        video_bytes: bytes,
        audio_prompt: str,
        audio_negative_prompt: str,
        duration_seconds: int,
        hf_token: Optional[str],
        cancel_check: Callable[[], bool],
        progress_cb: Callable[[float], None],
    ) -> bytes:
        """Uploads a silent MP4 to MMAudio and returns a muxed MP4 with synchronized sound."""
        uploaded_video_path = upload_to_gradio_space(
            MMAUDIO_SPACE,
            video_bytes,
            "input.mp4",
            "video/mp4",
            hf_token=hf_token,
        )
        if progress_cb:
            progress_cb(0.2)

        payload = [
            make_gradio_file_data(
                MMAUDIO_SPACE,
                uploaded_video_path,
                "input.mp4",
                len(video_bytes),
                "video/mp4",
            ),
            audio_prompt,
            audio_negative_prompt,
            -1,
            25,
            4.5,
            float(duration_seconds),
        ]
        result = call_gradio_space_sse(
            MMAUDIO_SPACE,
            "video_to_audio",
            payload,
            hf_token=hf_token,
            timeout=180,
            cancel_check=cancel_check,
            progress_cb=lambda f: progress_cb(0.2 + f * 0.75),
        )
        muxed_bytes = download_gradio_file(MMAUDIO_SPACE, result[0], hf_token=hf_token)
        if progress_cb:
            progress_cb(1.0)
        return muxed_bytes

    @classmethod
    def list_videos(cls) -> List[GeneratedVideoRecord]:
        """Lists persisted video metadata records sorted newest-first."""
        records: List[GeneratedVideoRecord] = []
        videos_dir = settings.GENERATED_VIDEOS_DIR
        if not videos_dir.exists():
            return records

        for meta_file in videos_dir.glob("*.json"):
            try:
                raw = json.loads(meta_file.read_text(encoding="utf-8"))
                record = GeneratedVideoRecord(**raw)
                mp4_file = videos_dir / record.filename
                if mp4_file.exists():
                    records.append(record)
            except Exception:
                continue

        records.sort(key=lambda r: r.created_at, reverse=True)
        return records

    @classmethod
    def delete_video(cls, video_id: str) -> bool:
        """Deletes a persisted video MP4 and its JSON metadata sidecar."""
        if not video_id or "/" in video_id or "\\" in video_id or ".." in video_id:
            return False

        videos_dir = settings.GENERATED_VIDEOS_DIR.resolve()
        deleted = False

        meta_path = (videos_dir / f"{video_id}.json").resolve()
        filename_from_meta: Optional[str] = None
        if meta_path.parent == videos_dir and meta_path.exists():
            try:
                raw = json.loads(meta_path.read_text(encoding="utf-8"))
                filename_from_meta = raw.get("filename")
            except Exception:
                pass
            meta_path.unlink(missing_ok=True)
            deleted = True

        target_name = filename_from_meta or f"{video_id}.mp4"
        mp4_path = (videos_dir / target_name).resolve()
        if mp4_path.parent == videos_dir and mp4_path.exists():
            mp4_path.unlink(missing_ok=True)
            deleted = True

        return deleted
