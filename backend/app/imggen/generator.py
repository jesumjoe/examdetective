import datetime
import io
import json
import math
import threading
import time
import urllib.error
import urllib.request
import uuid
from typing import Callable, Dict, List, Literal, Optional, Tuple

from PIL import Image

from app.core.config import settings
from app.models.schemas import GeneratedImageRecord, ImageGenerationJobStatus
from app.utils.google_ai_studio import generate_image as gemini_generate_image, has_google_ai_studio_key
from app.utils.study_grounding import ground_image_prompt

HF_DIMENSIONS: Dict[str, Tuple[int, int]] = {
    "square": (1024, 1024),
    "landscape": (1152, 768),
    "portrait": (768, 1152),
}

HORDE_DIMENSIONS: Dict[str, Tuple[int, int]] = {
    "square": (512, 512),
    "landscape": (768, 512),
    "portrait": (512, 768),
}

STYLE_PRESETS: Dict[str, Dict] = {
    "natural": {
        "suffix": "",
        "negative": "blurry, low quality, distorted, watermark, signature",
        "horde_models": ["Deliberate 3.0", "AbsoluteReality", "Dreamshaper", "stable_diffusion"],
    },
    "photorealistic": {
        "suffix": ", photorealistic, highly detailed, sharp focus, natural lighting",
        "negative": "cartoon, anime, drawing, painting, blurry, low quality, watermark, deformed",
        "horde_models": ["AbsoluteReality", "ICBINP - I Can't Believe It's Not Photography", "Realistic Vision", "Deliberate 3.0", "stable_diffusion"],
    },
    "illustration": {
        "suffix": ", clean digital illustration, crisp linework, vibrant balanced lighting, concept art",
        "negative": "blurry, muddy colors, lowres, watermark, signature, deformed",
        "horde_models": ["Dreamshaper", "Rev Animated", "Deliberate 3.0", "stable_diffusion"],
    },
    "diagram": {
        "suffix": ", clean isometric technical diagram, minimalist vector educational illustration, clear structure",
        "negative": "photographic clutter, blurry, messy background, illegible text, watermark",
        "horde_models": ["Deliberate 3.0", "Dreamshaper", "Rev Animated", "stable_diffusion"],
    },
    "anime": {
        "suffix": ", high quality anime artwork, clean cel shading, vivid illustration",
        "negative": "3d render, photo, blurry, bad anatomy, extra fingers, watermark",
        "horde_models": ["Counterfeit", "MeinaMix", "Anything v5", "Rev Animated", "stable_diffusion"],
    },
}


class JobCancelledError(RuntimeError):
    """Raised internally when a user cancels an active image generation job."""


class PromptImageGenerator:
    """
    Generates images from any text prompt using a cascading open-source pipeline:
      1. Hugging Face ZeroGPU FLUX.1-schnell (fast HD ~3-6s)
      2. Hugging Face ZeroGPU Stable Diffusion 3.5 Large Turbo (fallback / negative prompt)
      3. AI Horde open distributed GPU cluster (unauthenticated fallback)
    Supports both synchronous generation and live progress-tracked background jobs.
    """

    FLUX_SPACE_URL = "https://black-forest-labs-flux-1-schnell.hf.space"
    SD35_SPACE_URL = "https://stabilityai-stable-diffusion-3-5-large-turbo.hf.space"
    HORDE_API_BASE = "https://aihorde.net/api/v2"

    _jobs_lock = threading.Lock()
    _jobs: Dict[str, Dict] = {}

    @classmethod
    def generate_image(
        cls,
        prompt: str = "",
        style: Literal["natural", "photorealistic", "illustration", "diagram", "anime"] = "natural",
        aspect_ratio: Literal["square", "landscape", "portrait"] = "square",
        negative_prompt: Optional[str] = None,
        steps: int = 22,
        seed: Optional[str] = None,
        selected_files: Optional[List[str]] = None,
    ) -> GeneratedImageRecord:
        return cls._execute_pipeline(
            prompt=prompt,
            style=style,
            aspect_ratio=aspect_ratio,
            negative_prompt=negative_prompt,
            steps=steps,
            seed=seed,
            selected_files=selected_files,
        )

    @classmethod
    def start_job(
        cls,
        prompt: str = "",
        style: Literal["natural", "photorealistic", "illustration", "diagram", "anime"] = "natural",
        aspect_ratio: Literal["square", "landscape", "portrait"] = "square",
        negative_prompt: Optional[str] = None,
        steps: int = 22,
        seed: Optional[str] = None,
        selected_files: Optional[List[str]] = None,
    ) -> ImageGenerationJobStatus:
        clean_prompt = (prompt or "").strip()
        clean_files = [f for f in (selected_files or []) if str(f).strip()]
        if not clean_prompt and not clean_files:
            raise ValueError("Please enter an image prompt or select study material files.")

        job_id = f"JOB-{str(uuid.uuid4())[:8].upper()}"
        now = time.time()
        initial_state = {
            "job_id": job_id,
            "status": "queued",
            "progress_percent": 8,
            "stage_label": "Analyzing linked study materials..." if clean_files else "Initializing image generation pipeline...",
            "queue_position": None,
            "wait_time_seconds": None,
            "eligible_workers": None,
            "active_render": False,
            "start_time": now,
            "elapsed_seconds": 0.0,
            "result": None,
            "error": None,
            "cancelled": False,
        }
        with cls._jobs_lock:
            cls._jobs[job_id] = initial_state

        def _worker():
            def _on_progress(update: Dict):
                with cls._jobs_lock:
                    job = cls._jobs.get(job_id)
                    if not job:
                        return
                    if "progress_percent" in update:
                        update["progress_percent"] = max(
                            job["progress_percent"], int(update["progress_percent"])
                        )
                    job.update(update)
                    job["elapsed_seconds"] = round(time.time() - job["start_time"], 1)

            def _is_cancelled() -> bool:
                with cls._jobs_lock:
                    return bool(cls._jobs.get(job_id, {}).get("cancelled"))

            try:
                record = cls._execute_pipeline(
                    prompt=clean_prompt,
                    style=style,
                    aspect_ratio=aspect_ratio,
                    negative_prompt=negative_prompt,
                    steps=steps,
                    seed=seed,
                    selected_files=clean_files,
                    on_progress=_on_progress,
                    is_cancelled=_is_cancelled,
                )
                with cls._jobs_lock:
                    job = cls._jobs.get(job_id)
                    if job and not job.get("cancelled"):
                        job.update({
                            "status": "completed",
                            "progress_percent": 100,
                            "stage_label": f"Image ready! ({record.model_used})",
                            "wait_time_seconds": 0,
                            "queue_position": 0,
                            "active_render": False,
                            "elapsed_seconds": round(time.time() - job["start_time"], 1),
                            "result": record,
                        })
            except JobCancelledError:
                with cls._jobs_lock:
                    job = cls._jobs.get(job_id)
                    if job:
                        job.update({
                            "status": "cancelled",
                            "active_render": False,
                            "stage_label": "Generation cancelled.",
                            "elapsed_seconds": round(time.time() - job["start_time"], 1),
                        })
            except Exception as err:
                with cls._jobs_lock:
                    job = cls._jobs.get(job_id)
                    if job and not job.get("cancelled"):
                        job.update({
                            "status": "failed",
                            "active_render": False,
                            "stage_label": "Generation failed.",
                            "elapsed_seconds": round(time.time() - job["start_time"], 1),
                            "error": str(err),
                        })

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        return cls.get_job_status(job_id)  # type: ignore[return-value]

    @classmethod
    def get_job_status(cls, job_id: str) -> Optional[ImageGenerationJobStatus]:
        with cls._jobs_lock:
            job = cls._jobs.get(job_id)
            if not job:
                return None

            is_active = job["status"] in ("queued", "processing", "finalizing")
            elapsed = round(time.time() - job["start_time"], 1) if is_active else job["elapsed_seconds"]

            # Smoothly advance active diffusion render progress between stream checkpoints
            pct = job["progress_percent"]
            if job["status"] == "processing" and job.get("active_render"):
                smooth_pct = int(24 + 66 * (1.0 - math.exp(-elapsed / 4.2)))
                pct = max(pct, min(90, smooth_pct))
                job["progress_percent"] = pct

            return ImageGenerationJobStatus(
                job_id=job["job_id"],
                status=job["status"],
                progress_percent=pct,
                stage_label=job["stage_label"],
                queue_position=job["queue_position"],
                wait_time_seconds=job["wait_time_seconds"],
                eligible_workers=job["eligible_workers"],
                elapsed_seconds=elapsed,
                result=job["result"],
                error=job["error"],
            )

    @classmethod
    def cancel_job(cls, job_id: str) -> bool:
        with cls._jobs_lock:
            job = cls._jobs.get(job_id)
            if not job:
                return False
            job["cancelled"] = True
            job["active_render"] = False
            if job["status"] in ("queued", "processing", "finalizing"):
                job["status"] = "cancelled"
                job["stage_label"] = "Generation cancelled."
            return True

    @classmethod
    def _execute_pipeline(
        cls,
        prompt: str,
        style: Literal["natural", "photorealistic", "illustration", "diagram", "anime"],
        aspect_ratio: Literal["square", "landscape", "portrait"],
        negative_prompt: Optional[str],
        steps: int,
        seed: Optional[str],
        selected_files: Optional[List[str]] = None,
        on_progress: Optional[Callable[[Dict], None]] = None,
        is_cancelled: Optional[Callable[[], bool]] = None,
    ) -> GeneratedImageRecord:
        clean_prompt = (prompt or "").strip()
        clean_files = [f for f in (selected_files or []) if str(f).strip()]
        if not clean_prompt and not clean_files:
            raise ValueError("Please enter an image prompt or select study material files.")

        grounded_topic: Optional[str] = None
        source_filenames: List[str] = []
        if clean_files:
            if on_progress:
                on_progress({
                    "status": "processing",
                    "active_render": False,
                    "progress_percent": 14,
                    "stage_label": "Extracting concepts from linked study materials...",
                })
            clean_prompt, source_filenames, grounded_topic = ground_image_prompt(
                clean_prompt, clean_files, style=style
            )

        style_cfg = STYLE_PRESETS.get(style, STYLE_PRESETS["natural"])
        hf_w, hf_h = HF_DIMENSIONS.get(aspect_ratio, (1024, 1024))
        effective_prompt = clean_prompt + style_cfg["suffix"]
        user_neg = (negative_prompt or "").strip()
        effective_negative = user_neg or style_cfg["negative"]
        seed_clean = seed.strip() if seed and seed.strip() else None

        t0 = time.time()
        raw_bytes: Optional[bytes] = None
        model_used = "FLUX.1-schnell"
        provider_name = "Hugging Face ZeroGPU"
        used_seed = seed_clean
        out_w, out_h = hf_w, hf_h

        tiers: List[str] = []
        if has_google_ai_studio_key():
            tiers.append("google_ai_studio")
        tiers.extend(["sd35", "flux", "horde"] if user_neg else ["flux", "sd35", "horde"])
        last_error: Optional[Exception] = None

        for tier in tiers:
            if is_cancelled and is_cancelled():
                raise JobCancelledError()

            try:
                if tier == "google_ai_studio":
                    if on_progress:
                        on_progress({
                            "status": "processing",
                            "active_render": True,
                            "progress_percent": 25,
                            "stage_label": "Generating image via Google AI Studio (Gemini Image)...",
                        })
                    raw_bytes, model_used = gemini_generate_image(
                        prompt=effective_prompt if not user_neg else f"{effective_prompt}. Avoid: {user_neg}",
                        aspect_ratio=aspect_ratio,
                    )
                    provider_name = "Google AI Studio"
                    try:
                        with Image.open(io.BytesIO(raw_bytes)) as im:
                            out_w, out_h = im.size
                    except Exception:
                        out_w, out_h = hf_w, hf_h
                    break

                elif tier == "flux":
                    if on_progress:
                        on_progress({
                            "status": "processing",
                            "active_render": True,
                            "progress_percent": 22,
                            "stage_label": "Generating HD image with FLUX.1-schnell (ZeroGPU)...",
                        })
                    raw_bytes, used_seed = cls._call_gradio_space(
                        base_url=cls.FLUX_SPACE_URL,
                        data_args=[
                            effective_prompt,
                            int(seed_clean) if (seed_clean and seed_clean.isdigit()) else 0,
                            not bool(seed_clean and seed_clean.isdigit()),
                            hf_w,
                            hf_h,
                            4,
                        ],
                        on_progress=on_progress,
                        is_cancelled=is_cancelled,
                    )
                    model_used = "FLUX.1-schnell"
                    provider_name = "Hugging Face ZeroGPU"
                    out_w, out_h = hf_w, hf_h
                    break

                elif tier == "sd35":
                    if on_progress:
                        on_progress({
                            "status": "processing",
                            "active_render": True,
                            "progress_percent": 26,
                            "stage_label": "Generating HD image with Stable Diffusion 3.5 Turbo (ZeroGPU)...",
                        })
                    raw_bytes, used_seed = cls._call_gradio_space(
                        base_url=cls.SD35_SPACE_URL,
                        data_args=[
                            effective_prompt,
                            effective_negative,
                            int(seed_clean) if (seed_clean and seed_clean.isdigit()) else 0,
                            not bool(seed_clean and seed_clean.isdigit()),
                            hf_w,
                            hf_h,
                            0.0,
                            4,
                        ],
                        on_progress=on_progress,
                        is_cancelled=is_cancelled,
                    )
                    model_used = "Stable Diffusion 3.5 Large Turbo"
                    provider_name = "Hugging Face ZeroGPU"
                    out_w, out_h = hf_w, hf_h
                    break

                elif tier == "horde":
                    horde_w, horde_h = HORDE_DIMENSIONS.get(aspect_ratio, (512, 512))
                    clamped_steps = max(12, min(30, int(steps)))
                    horde_prompt = f"{effective_prompt} ### {effective_negative}"
                    if on_progress:
                        on_progress({
                            "status": "queued",
                            "active_render": False,
                            "progress_percent": 20,
                            "stage_label": "Routing to AI Horde Open GPU cluster...",
                        })
                    raw_bytes, _, model_used, used_seed = cls._run_ai_horde_job(
                        horde_prompt=horde_prompt,
                        width=horde_w,
                        height=horde_h,
                        steps=clamped_steps,
                        models=style_cfg["horde_models"],
                        seed=seed_clean,
                        on_progress=on_progress,
                        is_cancelled=is_cancelled,
                    )
                    provider_name = "AI Horde (Open Diffusion)"
                    out_w, out_h = horde_w, horde_h
                    break

            except JobCancelledError:
                raise
            except Exception as exc:
                last_error = exc
                print(f"[Notice] Image tier '{tier}' unavailable: {exc}")
                continue

        if raw_bytes is None:
            raise RuntimeError(str(last_error or "All image generation engines are currently unavailable."))

        if on_progress:
            on_progress({
                "status": "finalizing",
                "active_render": False,
                "progress_percent": 96,
                "stage_label": "Saving generated image locally...",
            })

        elapsed = round(time.time() - t0, 2)
        ext = cls._detect_image_ext(raw_bytes)
        image_id = f"IMG-{str(uuid.uuid4())[:8].upper()}"
        filename = f"{image_id}.{ext}"

        images_dir = settings.GENERATED_IMAGES_DIR
        images_dir.mkdir(parents=True, exist_ok=True)
        (images_dir / filename).write_bytes(raw_bytes)

        record = GeneratedImageRecord(
            image_id=image_id,
            prompt=clean_prompt,
            negative_prompt=effective_negative,
            style=style,
            aspect_ratio=aspect_ratio,
            width=out_w,
            height=out_h,
            model_used=model_used,
            provider=provider_name,
            seed=used_seed,
            image_url=f"/api/images/file/{filename}",
            filename=filename,
            generation_seconds=elapsed,
            source_files=source_filenames,
            grounded_topic=grounded_topic,
            created_at=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        )

        (images_dir / f"{image_id}.json").write_text(
            record.model_dump_json(indent=2), encoding="utf-8"
        )
        return record

    @classmethod
    def _call_gradio_space(
        cls,
        base_url: str,
        data_args: List,
        on_progress: Optional[Callable[[Dict], None]] = None,
        is_cancelled: Optional[Callable[[], bool]] = None,
    ) -> Tuple[bytes, Optional[str]]:
        token = (settings.HUGGINGFACE_API_KEY or "").strip()
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "ExamDetective/1.0",
        }
        if token and token != "your_huggingface_token_here":
            headers["Authorization"] = f"Bearer {token}"

        req = urllib.request.Request(
            f"{base_url}/gradio_api/call/infer",
            data=json.dumps({"data": data_args}).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=18) as resp:
            event_info = json.loads(resp.read().decode("utf-8"))

        event_id = event_info.get("event_id")
        if not event_id:
            raise RuntimeError("Space did not return an event_id.")

        stream_headers = {"User-Agent": "ExamDetective/1.0"}
        if "Authorization" in headers:
            stream_headers["Authorization"] = headers["Authorization"]

        stream_req = urllib.request.Request(
            f"{base_url}/gradio_api/call/infer/{event_id}",
            headers=stream_headers,
        )

        completed_data = None
        last_event = ""
        with urllib.request.urlopen(stream_req, timeout=45) as sr:
            for raw_line in sr:
                if is_cancelled and is_cancelled():
                    raise JobCancelledError()
                line = raw_line.decode("utf-8", errors="ignore").strip()
                if line.startswith("event:"):
                    last_event = line.split(":", 1)[1].strip()
                elif line.startswith("data:") and last_event == "complete":
                    completed_data = json.loads(line.split(":", 1)[1].strip())
                    break
                elif line.startswith("data:") and last_event == "error":
                    err_payload = line.split(":", 1)[1].strip()
                    raise RuntimeError(f"ZeroGPU space error: {err_payload}")

        if not completed_data or not isinstance(completed_data, list):
            raise RuntimeError("Space completed without returning image payload.")

        img_entry = completed_data[0]
        if not isinstance(img_entry, dict) or not img_entry.get("url"):
            raise RuntimeError("Space output missing image URL.")

        used_seed = str(completed_data[1]) if len(completed_data) > 1 and completed_data[1] is not None else None

        if on_progress:
            on_progress({
                "status": "finalizing",
                "active_render": False,
                "progress_percent": 92,
                "stage_label": "Downloading generated HD image...",
            })

        dl_req = urllib.request.Request(img_entry["url"], headers=stream_headers)
        with urllib.request.urlopen(dl_req, timeout=25) as ir:
            raw_bytes = ir.read()

        if len(raw_bytes) < 1000:
            raise RuntimeError("Downloaded image file was empty or invalid.")
        return raw_bytes, used_seed

    @classmethod
    def list_images(cls) -> List[GeneratedImageRecord]:
        images_dir = settings.GENERATED_IMAGES_DIR
        if not images_dir.exists():
            return []

        records: List[GeneratedImageRecord] = []
        for meta_file in images_dir.glob("*.json"):
            try:
                data = json.loads(meta_file.read_text(encoding="utf-8"))
                rec = GeneratedImageRecord(**data)
                if (images_dir / rec.filename).exists():
                    records.append(rec)
            except Exception:
                continue

        records.sort(key=lambda r: r.created_at, reverse=True)
        return records

    @classmethod
    def delete_image(cls, image_id: str) -> bool:
        images_dir = settings.GENERATED_IMAGES_DIR
        meta_path = images_dir / f"{image_id}.json"
        deleted = False

        if meta_path.exists():
            try:
                data = json.loads(meta_path.read_text(encoding="utf-8"))
                img_path = images_dir / data.get("filename", "")
                if img_path.exists() and img_path.resolve().parent == images_dir.resolve():
                    img_path.unlink()
            except Exception:
                pass
            meta_path.unlink()
            deleted = True

        return deleted

    @classmethod
    def _run_ai_horde_job(
        cls,
        horde_prompt: str,
        width: int,
        height: int,
        steps: int,
        models: List[str],
        seed: Optional[str],
        on_progress: Optional[Callable[[Dict], None]] = None,
        is_cancelled: Optional[Callable[[], bool]] = None,
    ) -> Tuple[bytes, str, str, Optional[str]]:
        api_key = (settings.AI_HORDE_API_KEY or "0000000000").strip() or "0000000000"
        headers = {
            "Content-Type": "application/json",
            "apikey": api_key,
            "Client-Agent": "ExamDetective:1.0:local",
            "User-Agent": "ExamDetective/1.0",
        }

        params: Dict = {
            "width": width,
            "height": height,
            "steps": steps,
            "n": 1,
            "cfg_scale": 7.5,
            "sampler_name": "k_euler_a",
        }
        if seed:
            params["seed"] = seed

        payload = {
            "prompt": horde_prompt,
            "params": params,
            "models": models,
            "nsfw": False,
            "censor_nsfw": True,
            "r2": True,
        }

        req = urllib.request.Request(
            f"{cls.HORDE_API_BASE}/generate/async",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                job_info = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Image worker rejected request ({e.code}): {detail}")

        horde_id = job_info.get("id")
        if not horde_id:
            raise RuntimeError("AI Horde did not return a job ID.")

        done = False
        initial_queue: Optional[int] = None
        for _ in range(300):  # up to ~10 mins if queued under heavy public traffic
            if is_cancelled and is_cancelled():
                cls._cancel_remote(horde_id, headers)
                raise JobCancelledError()

            time.sleep(2.0)

            if is_cancelled and is_cancelled():
                cls._cancel_remote(horde_id, headers)
                raise JobCancelledError()

            chk_req = urllib.request.Request(
                f"{cls.HORDE_API_BASE}/generate/check/{horde_id}",
                headers={"Client-Agent": "ExamDetective:1.0:local", "User-Agent": "ExamDetective/1.0"},
            )
            with urllib.request.urlopen(chk_req, timeout=15) as r:
                st = json.loads(r.read().decode("utf-8"))

            processing = st.get("processing", 0)
            queue_pos = st.get("queue_position", 0)
            wait_time = st.get("wait_time", 0)
            eligible = st.get("eligible_workers", 0)

            if queue_pos and (initial_queue is None or queue_pos > initial_queue):
                initial_queue = queue_pos

            if on_progress:
                if st.get("done"):
                    pct = 92
                    status_name = "finalizing"
                    label = "Render complete — downloading image..."
                    active = False
                elif processing > 0:
                    pct = 62
                    status_name = "processing"
                    eta_str = f"~{wait_time}s left" if wait_time else "finishing up"
                    label = f"Rendering on AI Horde GPU ({eta_str} • {eligible} workers)..."
                    active = True
                else:
                    if initial_queue and initial_queue > 0:
                        drain_ratio = max(0.0, min(1.0, (initial_queue - queue_pos) / initial_queue))
                        pct = 20 + int(drain_ratio * 38)
                    else:
                        pct = 24
                    status_name = "queued"
                    q_str = f"Queue #{queue_pos}" if queue_pos else "Assigning worker"
                    eta_str = f"~{wait_time}s ETA" if wait_time else "starting shortly"
                    label = f"{q_str} ({eta_str} • {eligible} workers eligible)..."
                    active = False

                on_progress({
                    "status": status_name,
                    "active_render": active,
                    "progress_percent": pct,
                    "stage_label": label,
                    "queue_position": queue_pos,
                    "wait_time_seconds": wait_time,
                    "eligible_workers": eligible,
                })

            if st.get("done"):
                done = True
                break
            if st.get("faulted") or st.get("is_possible") is False:
                cls._cancel_remote(horde_id, headers)
                raise RuntimeError("No eligible image worker was able to complete this job.")

        if not done:
            cls._cancel_remote(horde_id, headers)
            raise RuntimeError("Image generation timed out waiting for an available GPU worker.")

        fin_req = urllib.request.Request(
            f"{cls.HORDE_API_BASE}/generate/status/{horde_id}",
            headers={"Client-Agent": "ExamDetective:1.0:local", "User-Agent": "ExamDetective/1.0"},
        )
        with urllib.request.urlopen(fin_req, timeout=20) as r:
            result = json.loads(r.read().decode("utf-8"))

        generations = result.get("generations", [])
        if not generations:
            raise RuntimeError("Worker returned no generated image.")

        gen = generations[0]
        img_url = gen.get("img")
        model_used = gen.get("model", "Open Diffusion")
        used_seed = str(gen.get("seed")) if gen.get("seed") is not None else seed

        if not img_url:
            raise RuntimeError("Generated image URL was missing.")

        with urllib.request.urlopen(urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as ir:
            raw_bytes = ir.read()

        ext = cls._detect_image_ext(raw_bytes)
        return raw_bytes, ext, model_used, used_seed

    @classmethod
    def _cancel_remote(cls, horde_id: str, headers: Dict[str, str]):
        try:
            del_req = urllib.request.Request(
                f"{cls.HORDE_API_BASE}/generate/status/{horde_id}",
                headers=headers,
                method="DELETE",
            )
            urllib.request.urlopen(del_req, timeout=8)
        except Exception:
            pass

    @staticmethod
    def _detect_image_ext(data: bytes) -> str:
        if data.startswith(b"\x89PNG"):
            return "png"
        if data.startswith(b"\xff\xd8\xff"):
            return "jpg"
        if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "webp"
        return "webp"
