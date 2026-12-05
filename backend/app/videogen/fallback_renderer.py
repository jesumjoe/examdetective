"""ZeroGPU-independent fallback video + synchronized audio renderer using AI Horde, NumPy, Pillow, and imageio-ffmpeg."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import io
import math
from pathlib import Path
import random
import subprocess
import tempfile
from typing import Callable, Dict, List, Optional, Tuple
import wave

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

from app.imggen.generator import JobCancelledError, PromptImageGenerator, STYLE_PRESETS
from app.utils.google_ai_studio import (
    generate_image as gemini_generate_image,
    generate_tts_wav as gemini_generate_tts_wav,
    has_google_ai_studio_key,
)
from app.utils.gradio_space import SpaceCancelledError


FPS = 24
SAMPLE_RATE = 44100

THEME_KEYWORDS: Dict[str, Tuple[str, ...]] = {
    "ocean": ("ocean", "wave", "waves", "sea", "beach", "surf", "coast", "shore", "water", "waterfall", "river", "lake"),
    "rain": ("rain", "rainfall", "storm", "thunder", "drizzle", "puddle", "cyberpunk", "neon", "alley"),
    "fire": ("fire", "campfire", "bonfire", "flame", "ember", "volcano", "lava", "fireplace", "torch"),
    "train": ("train", "locomotive", "steam", "rail", "viaduct", "whistle", "railway", "engine"),
    "snow": ("snow", "winter", "blizzard", "frost", "glacier", "arctic", "ice"),
    "forest": ("forest", "woods", "pine", "tree", "trees", "meadow", "jungle", "bird", "wind", "starry", "night"),
}


def detect_scene_theme(prompt: str, audio_prompt: str = "") -> str:
    """Selects a unified visual + soundscape profile from keywords in prompts."""
    text = f"{prompt} {audio_prompt}".lower()
    best_theme = "default"
    best_hits = 0
    for theme, keywords in THEME_KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in text)
        if hits > best_hits:
            best_hits = hits
            best_theme = theme
    return best_theme


def _render_horde_keyframe(
    horde_prompt: str,
    width: int,
    height: int,
    seed: Optional[int],
    is_cancelled: Callable[[], bool],
) -> Tuple[bytes, str, Optional[str]]:
    """Requests one AI Horde keyframe within anonymous zero-kudos budget (<= 585px)."""
    if width > height:
        horde_w, horde_h = 576, 384
    elif height > width:
        horde_w, horde_h = 384, 576
    else:
        horde_w, horde_h = 512, 512

    models = STYLE_PRESETS["natural"]["horde_models"]
    try:
        raw_bytes, _, model_used, used_seed = PromptImageGenerator._run_ai_horde_job(
            horde_prompt=horde_prompt,
            width=horde_w,
            height=horde_h,
            steps=18,
            models=models,
            seed=str(seed) if seed is not None else None,
            on_progress=None,
            is_cancelled=is_cancelled,
        )
        return raw_bytes, model_used, used_seed
    except JobCancelledError as exc:
        raise SpaceCancelledError("Cancelled by user.") from exc


def _generate_procedural_backdrop(width: int, height: int, theme: str, seed: int) -> Image.Image:
    """Creates a clean atmospheric gradient backdrop if AI Horde workers are offline too."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0.0, 1.0, height)[:, None]
    x = np.linspace(0.0, 1.0, width)[None, :]

    palettes = {
        "ocean": ((12, 34, 66), (28, 124, 148), (242, 166, 94)),
        "rain": ((14, 18, 36), (34, 48, 86), (186, 68, 152)),
        "fire": ((12, 18, 28), (44, 24, 20), (236, 118, 42)),
        "train": ((32, 38, 46), (112, 92, 68), (222, 162, 96)),
        "snow": ((18, 28, 48), (74, 102, 134), (218, 232, 244)),
        "forest": ((10, 20, 32), (24, 52, 44), (118, 178, 132)),
        "default": ((18, 22, 44), (58, 52, 112), (214, 142, 128)),
    }
    top, mid, glow = palettes.get(theme, palettes["default"])
    horizon = 0.55 + 0.08 * np.sin(x * math.pi * 2.0 + rng.uniform(0, 3.14))
    w_top = np.clip(1.0 - y * 1.4, 0.0, 1.0)
    w_low = np.clip((y - 0.35) * 1.5, 0.0, 1.0)
    w_mid = np.clip(1.0 - w_top - w_low, 0.0, 1.0)

    rgb = np.zeros((height, width, 3), dtype=np.float32)
    for ch in range(3):
        base = w_top * top[ch] + w_mid * mid[ch] + w_low * glow[ch]
        wave = 14.0 * np.sin(x * 8.0 + y * 5.0 + ch) * np.exp(-((y - horizon) ** 2) * 18.0)
        rgb[:, :, ch] = np.clip(base + wave, 0.0, 255.0)
    return Image.fromarray(rgb.astype(np.uint8), mode="RGB").filter(ImageFilter.GaussianBlur(radius=1.2))


def _prep_canvas(image_bytes: Optional[bytes], target_w: int, target_h: int, theme: str, seed: int) -> np.ndarray:
    """Loads image bytes onto an oversized RGB numpy canvas (1.28x target) for smooth sub-pixel panning."""
    canvas_w = int(target_w * 1.28)
    canvas_h = int(target_h * 1.28)
    if image_bytes:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        src_ratio = img.width / max(1, img.height)
        dst_ratio = canvas_w / max(1, canvas_h)
        if src_ratio > dst_ratio:
            new_h = canvas_h
            new_w = max(canvas_w, int(round(canvas_h * src_ratio)))
        else:
            new_w = canvas_w
            new_h = max(canvas_h, int(round(canvas_w / src_ratio)))
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        left = max(0, (new_w - canvas_w) // 2)
        top = max(0, (new_h - canvas_h) // 2)
        img = img.crop((left, top, left + canvas_w, top + canvas_h))
        img = ImageEnhance.Contrast(img).enhance(1.06)
    else:
        img = _generate_procedural_backdrop(canvas_w, canvas_h, theme, seed)
    return np.asarray(img, dtype=np.float32)


def _crop_ken_burns(canvas: np.ndarray, out_w: int, out_h: int, t_norm: float, pan_dir: int = 1) -> np.ndarray:
    """Extracts a smooth cubic-eased zoomed & panned frame using bilinear resampling via Pillow."""
    # Smoothstep easing for zero jerky motion at edges
    ease = t_norm * t_norm * (3.0 - 2.0 * t_norm)
    zoom = 1.0 + (0.14 * ease if pan_dir > 0 else 0.14 * (1.0 - ease))

    ch, cw, _ = canvas.shape
    crop_w = cw / zoom
    crop_h = crop_w * (out_h / out_w)
    if crop_h > ch:
        crop_h = ch / zoom
        crop_w = crop_h * (out_w / out_h)

    slack_x = max(0.0, cw - crop_w)
    slack_y = max(0.0, ch - crop_h)
    x0 = slack_x * (0.15 + 0.70 * ease if pan_dir > 0 else 0.85 - 0.70 * ease)
    y0 = slack_y * (0.35 + 0.30 * math.sin(ease * math.pi))

    box = (x0, y0, min(float(cw), x0 + crop_w), min(float(ch), y0 + crop_h))
    pil_src = Image.fromarray(canvas.astype(np.uint8), mode="RGB")
    cropped = pil_src.resize((out_w, out_h), Image.Resampling.BILINEAR, box=box)
    return np.asarray(cropped, dtype=np.float32)


def _apply_atmospheric_fx(
    frame: np.ndarray,
    theme: str,
    t_sec: float,
    rng_seed: int,
    particles: List[Tuple[float, float, float, float, float]],
) -> np.ndarray:
    """Adds subtle vectorized atmospheric motion (rain streaks, embers, surf sparkles, mist, motes)."""
    h, w, _ = frame.shape
    out = frame.copy()

    if theme == "ocean":
        # Gentle animated water shimmer in lower half
        y_idx = np.arange(int(h * 0.52), h, dtype=np.float32)[:, None]
        wave = np.sin(y_idx * 0.16 - t_sec * 5.0) * 6.5 + np.cos(y_idx * 0.09 + t_sec * 3.1) * 4.5
        out[int(h * 0.52):, :, 1] = np.clip(out[int(h * 0.52):, :, 1] + wave * 0.6, 0, 255)
        out[int(h * 0.52):, :, 2] = np.clip(out[int(h * 0.52):, :, 2] + wave * 1.1, 0, 255)

    elif theme == "fire":
        # Warm firelight flicker in lower-center region
        flicker = 1.0 + 0.07 * math.sin(t_sec * 11.3) + 0.05 * math.cos(t_sec * 17.7)
        out[:, :, 0] = np.clip(out[:, :, 0] * flicker, 0, 255)

    elif theme == "rain":
        # Subtle lightning/neon ambient glow pulse around midpoint
        pulse = math.exp(-((t_sec - 1.35) ** 2) * 18.0) * 28.0
        if pulse > 0.5:
            out = np.clip(out + pulse, 0, 255)

    elif theme == "train":
        # Subtle rail vibration + drifting top mist highlight
        mist_shift = (t_sec * 45.0) % w
        x_grid = np.arange(w, dtype=np.float32)[None, :]
        mist_band = np.exp(-((np.arange(int(h * 0.48), dtype=np.float32)[:, None] - h * 0.24) ** 2) / (2.0 * (h * 0.14) ** 2))
        clouds = 0.5 + 0.5 * np.sin((x_grid - mist_shift) * 0.025)
        mist_alpha = mist_band * clouds * 24.0
        out[:int(h * 0.48), :, :] = np.clip(out[:int(h * 0.48), :, :] + mist_alpha[:, :, None], 0, 255)

    # Vectorized atmospheric particles (rain streaks, rising embers, snow, bokeh motes)
    for px0, py0, vx, vy, radius in particles:
        cx = int(((px0 + vx * t_sec) % 1.0) * (w - 1))
        cy = int(((py0 + vy * t_sec) % 1.0) * (h - 1))
        if theme == "rain":
            length = max(6, int(radius * 6))
            for k in range(length):
                rx = min(w - 1, max(0, cx - k // 3))
                ry = min(h - 1, max(0, cy + k))
                out[ry, rx, :] = np.clip(out[ry, rx, :] * 0.6 + np.array([150.0, 185.0, 225.0]), 0, 255)
        else:
            r = max(1, int(radius))
            y1, y2 = max(0, cy - r), min(h, cy + r + 1)
            x1, x2 = max(0, cx - r), min(w, cx + r + 1)
            tint = np.array([255.0, 175.0, 75.0]) if theme == "fire" else np.array([245.0, 248.0, 255.0])
            alpha = 0.55 if theme in ("fire", "snow") else 0.35
            out[y1:y2, x1:x2, :] = np.clip(out[y1:y2, x1:x2, :] * (1.0 - alpha) + tint * alpha, 0, 255)

    return out.astype(np.uint8)


def _pink_noise(rng: np.random.Generator, n: int) -> np.ndarray:
    """Generates smooth pink-ish noise via cumulative damped smoothing."""
    white = rng.standard_normal(n).astype(np.float32)
    # Sum several multi-scale cosine-smoothed bands for natural rushing air/water sound
    out = np.zeros(n, dtype=np.float32)
    b0 = b1 = b2 = 0.0
    # Vectorized IIR approximation via FFT weighting (1/sqrt(f+1)) for fast numpy performance
    spec = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n, d=1.0 / SAMPLE_RATE)
    shaping = 1.0 / np.sqrt(freqs + 25.0)
    shaped = np.fft.irfft(spec * shaping, n=n).astype(np.float32)
    peak = np.max(np.abs(shaped)) or 1.0
    return shaped / peak


def _synthesize_synchronized_audio_wav(
    out_wav: Path,
    theme: str,
    duration_seconds: float,
    seed: int,
) -> None:
    """Synthesizes a stereo 44.1 kHz WAV soundscape synced to the visual timeline."""
    rng = np.random.default_rng(seed)
    n = int(round(duration_seconds * SAMPLE_RATE))
    t = np.linspace(0.0, duration_seconds, n, endpoint=False, dtype=np.float32)
    pink = _pink_noise(rng, n)
    pink_r = _pink_noise(rng, n)

    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    if theme == "ocean":
        # Two rolling wave swells synced across start-to-end + coastal wind shimmer
        swell = 0.25 + 0.70 * (0.5 - 0.5 * np.cos(2.0 * math.pi * (t / max(0.8, duration_seconds * 0.5)))) ** 1.4
        left = pink * swell * 0.65 + np.sin(2.0 * math.pi * 62.0 * t) * swell * 0.08
        right = pink_r * swell * 0.65 + np.sin(2.0 * math.pi * 64.0 * t) * swell * 0.08

    elif theme == "rain":
        # Steady rain + crisp droplet transients + deep thunder roll near 45% transition
        drops = (rng.random(n) > 0.996).astype(np.float32) * rng.uniform(-0.35, 0.35, n).astype(np.float32)
        thunder_t = duration_seconds * 0.45
        thunder_env = np.exp(-((t - thunder_t) ** 2) / 0.22).astype(np.float32)
        thunder = _pink_noise(rng, n) * np.sin(2.0 * math.pi * 48.0 * t) * thunder_env * 0.9
        left = pink * 0.5 + drops + thunder
        right = pink_r * 0.5 + np.roll(drops, 200) + thunder

    elif theme == "fire":
        # Warm hearth rumble + random wood crackle pops + night breeze & subtle crickets
        crackle_mask = rng.random(n) > 0.9985
        crackles = crackle_mask.astype(np.float32) * rng.uniform(0.3, 0.85, n).astype(np.float32)
        crackle_env = np.convolve(crackles, np.exp(-np.arange(180) / 35.0), mode="same").astype(np.float32)
        cricket = np.sin(2.0 * math.pi * 4100.0 * t) * (np.sin(2.0 * math.pi * 14.0 * t) > 0.2) * (np.sin(2.0 * math.pi * 0.9 * t) > 0.0) * 0.05
        left = pink * 0.32 + crackle_env * 0.55 + cricket
        right = pink_r * 0.32 + np.roll(crackle_env, 140) * 0.55 + cricket * 0.8

    elif theme == "train":
        # Rhythmic chugging pulses + two-tone whistle echoing at scene midpoint
        chug_rate = 3.2
        chug_env = np.maximum(0.0, np.sin(2.0 * math.pi * chug_rate * t)) ** 2.0
        chug = pink * (0.22 + 0.65 * chug_env)
        whistle_env = np.exp(-((t - duration_seconds * 0.52) ** 2) / 0.14).astype(np.float32)
        whistle = (np.sin(2.0 * math.pi * 392.0 * t) + 0.8 * np.sin(2.0 * math.pi * 493.88 * t)) * whistle_env * 0.22
        left = chug + whistle
        right = pink_r * (0.22 + 0.65 * chug_env) + whistle * 0.92

    else:
        # Warm cinematic harmonic pad + transition breeze swell aligned with crossfade midpoint
        chord = (
            0.22 * np.sin(2.0 * math.pi * 130.81 * t)
            + 0.16 * np.sin(2.0 * math.pi * 196.00 * t)
            + 0.12 * np.sin(2.0 * math.pi * 261.63 * t)
            + 0.08 * np.sin(2.0 * math.pi * 329.63 * t)
        ).astype(np.float32)
        whoosh = np.exp(-((t - duration_seconds * 0.50) ** 2) / 0.18).astype(np.float32)
        pad_env = 0.55 + 0.45 * np.sin(math.pi * t / max(0.5, duration_seconds))
        left = chord * pad_env + pink * (0.14 + 0.28 * whoosh)
        right = chord * pad_env * 0.96 + pink_r * (0.14 + 0.28 * whoosh)

    # Click-free 100ms linear fade in/out & normalization
    fade = min(n // 4, int(SAMPLE_RATE * 0.10))
    if fade > 0:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        left[:fade] *= ramp
        right[:fade] *= ramp
        left[-fade:] *= ramp[::-1]
        right[-fade:] *= ramp[::-1]

    stereo = np.stack([left, right], axis=1)
    peak = float(np.max(np.abs(stereo))) or 1.0
    stereo = (np.clip(stereo / max(1.0, peak * 1.15), -1.0, 1.0) * 32767.0).astype(np.int16)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(stereo.tobytes())


def render_fallback_video(
    *,
    prompt: str,
    audio_prompt: str,
    include_audio: bool,
    width: int,
    height: int,
    duration_seconds: int,
    seed: Optional[int],
    is_cancelled: Callable[[], bool],
    progress_cb: Callable[[int, str], None],
    narration_script: Optional[str] = None,
    aspect_ratio: str = "landscape",
) -> Tuple[bytes, bool, str, Optional[str], Optional[str]]:
    """
    Renders an H.264 MP4 clip with synchronized stereo AAC audio (and Google AI Studio TTS
    voiceover when available), using Google AI Studio or AI Horde keyframes + smooth motion.
    """
    used_seed = seed if seed is not None else random.randint(1, 2**31 - 1)
    theme = detect_scene_theme(prompt, audio_prompt)

    progress_cb(
        18,
        "Generating visual keyframes via Google AI Studio..."
        if has_google_ai_studio_key()
        else "ZeroGPU busy — generating AI scene keyframes via AI Horde GPU cluster...",
    )

    keyframe_a: Optional[bytes] = None
    keyframe_b: Optional[bytes] = None
    horde_model = "Procedural Backdrop"

    p1 = f"{prompt}, cinematic composition, establishing shot, highly detailed"
    p2 = f"{prompt}, cinematic dynamic angle, atmospheric motion, vibrant depth"

    def _fetch_keyframe(kf_prompt: str, kf_seed: int) -> Tuple[bytes, str, Optional[str]]:
        if has_google_ai_studio_key():
            try:
                img_bytes, gem_model = gemini_generate_image(kf_prompt, aspect_ratio=aspect_ratio)
                return img_bytes, f"Google AI Studio ({gem_model})", str(kf_seed)
            except Exception as g_exc:
                print(f"[Notice] Google AI Studio keyframe fallback to AI Horde: {g_exc}")
        return _render_horde_keyframe(kf_prompt, width, height, kf_seed, is_cancelled)

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut1 = pool.submit(_fetch_keyframe, p1, used_seed)
        fut2 = pool.submit(_fetch_keyframe, p2, used_seed + 1)
        try:
            keyframe_a, horde_model, resolved_seed = fut1.result(timeout=120)
            if resolved_seed and str(resolved_seed).isdigit():
                used_seed = int(resolved_seed)
            progress_cb(40, "Keyframe 1 ready — finishing scene evolution frame...")
        except SpaceCancelledError:
            raise
        except Exception as exc_a:
            print(f"[Notice] Keyframe A failed: {exc_a}")
            keyframe_a = None

        if is_cancelled():
            raise SpaceCancelledError("Cancelled by user.")

        try:
            keyframe_b, horde_model_b, _ = fut2.result(timeout=90)
            if horde_model == "Procedural Backdrop":
                horde_model = horde_model_b
        except SpaceCancelledError:
            raise
        except Exception as exc_b:
            print(f"[Notice] Keyframe B failed: {exc_b}")
            keyframe_b = None

    if is_cancelled():
        raise SpaceCancelledError("Cancelled by user.")

    progress_cb(56, "Animating smooth 24fps motion & atmospheric depth...")

    canvas_a = _prep_canvas(keyframe_a, width, height, theme, used_seed)
    canvas_b = _prep_canvas(keyframe_b, width, height, theme, used_seed + 1) if keyframe_b else canvas_a

    # Deterministic atmospheric particle field
    prng = random.Random(used_seed)
    particle_count = 36 if theme == "rain" else 22
    particles: List[Tuple[float, float, float, float, float]] = []
    for _ in range(particle_count):
        if theme == "rain":
            particles.append((prng.random(), prng.random(), -0.18, 1.35 + prng.random() * 0.4, 1.5 + prng.random()))
        elif theme == "fire":
            particles.append((prng.random(), prng.random(), prng.uniform(-0.04, 0.04), -0.25 - prng.random() * 0.25, 1.2 + prng.random() * 1.5))
        elif theme == "snow":
            particles.append((prng.random(), prng.random(), prng.uniform(-0.05, 0.06), 0.18 + prng.random() * 0.16, 1.4 + prng.random() * 1.6))
        else:
            particles.append((prng.random(), prng.random(), prng.uniform(0.01, 0.04), prng.uniform(-0.03, 0.02), 1.0 + prng.random() * 1.3))

    effective_duration = max(3, int(duration_seconds or 5))
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    audio_label: Optional[str] = None

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        out_mp4 = tmp_path / "fallback.mp4"
        wav_path = tmp_path / "audio.wav"
        tts_path = tmp_path / "tts.wav"
        has_tts_track = False

        if include_audio:
            progress_cb(68, "Synthesizing 44.1kHz synchronized stereo audio track...")
            audio_label = f"Procedural {theme.title()} Soundscape DSP (44.1kHz)"
            if narration_script and has_google_ai_studio_key():
                try:
                    tts_bytes, tts_label = gemini_generate_tts_wav(narration_script)
                    tts_path.write_bytes(tts_bytes)
                    with wave.open(io.BytesIO(tts_bytes), "rb") as twf:
                        tts_secs = twf.getnframes() / float(max(1, twf.getframerate()))
                    effective_duration = max(effective_duration, int(math.ceil(tts_secs)) + 1)
                    has_tts_track = True
                    audio_label = f"{tts_label} + Soundscape"
                except Exception as tts_exc:
                    print(f"[Notice] Google AI Studio TTS skipped: {tts_exc}")
            _synthesize_synchronized_audio_wav(wav_path, theme, float(effective_duration), used_seed)

        total_frames = max(24, effective_duration * FPS)

        cmd = [
            ffmpeg_exe,
            "-y",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{width}x{height}",
            "-r",
            str(FPS),
            "-i",
            "pipe:0",
        ]
        if include_audio:
            cmd.extend(["-i", str(wav_path)])
            if has_tts_track:
                cmd.extend(["-i", str(tts_path)])
                cmd.extend([
                    "-filter_complex",
                    "[1:a]volume=0.22[amb];[2:a]volume=1.0[vox];[amb][vox]amix=inputs=2:duration=first:dropout_transition=0.2[aout]",
                    "-map",
                    "0:v",
                    "-map",
                    "[aout]",
                ])
        cmd.extend([
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "veryfast",
            "-crf",
            "20",
        ])
        if include_audio:
            cmd.extend(["-c:a", "aac", "-b:a", "192k", "-shortest"])
        cmd.extend(["-movflags", "+faststart", str(out_mp4)])

        progress_cb(76, "Encoding MP4 video + AAC audio stream...")
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

        try:
            assert proc.stdin is not None
            for idx in range(total_frames):
                if is_cancelled():
                    proc.kill()
                    raise SpaceCancelledError("Cancelled by user.")

                t_norm = idx / max(1, total_frames - 1)
                t_sec = idx / float(FPS)

                frame_a = _crop_ken_burns(canvas_a, width, height, t_norm, pan_dir=1)
                if keyframe_b:
                    blend = min(1.0, max(0.0, (t_norm - 0.38) / 0.26))
                    blend = blend * blend * (3.0 - 2.0 * blend)
                    if blend > 0.0:
                        frame_b = _crop_ken_burns(canvas_b, width, height, t_norm, pan_dir=-1)
                        blended = frame_a * (1.0 - blend) + frame_b * blend
                    else:
                        blended = frame_a
                else:
                    blended = frame_a

                final_rgb = _apply_atmospheric_fx(blended, theme, t_sec, used_seed, particles)
                proc.stdin.write(final_rgb.tobytes())

                if idx % 12 == 0:
                    pct = 76 + int((idx / total_frames) * 16)
                    progress_cb(pct, "Encoding MP4 video + AAC audio stream...")

            proc.stdin.close()
            _, stderr_data = proc.communicate(timeout=60)
            if proc.returncode != 0:
                err_txt = stderr_data.decode("utf-8", errors="replace")[-500:]
                raise RuntimeError(f"FFmpeg muxing failed: {err_txt}")

        except SpaceCancelledError:
            raise
        except Exception:
            if proc.poll() is None:
                proc.kill()
            raise

        mp4_bytes = out_mp4.read_bytes()

    if keyframe_a:
        model_label = horde_model if "Google AI Studio" in horde_model else f"{horde_model} (AI Horde Motion)"
    else:
        model_label = "Procedural Motion Studio"
    return mp4_bytes, include_audio, model_label, audio_label, str(used_seed)


def mux_audio_onto_mp4(
    silent_mp4: bytes,
    prompt: str,
    audio_prompt: str,
    duration_seconds: int,
    seed: Optional[int],
    narration_script: Optional[str] = None,
) -> Tuple[bytes, str]:
    """Synthesizes theme-matched 44.1kHz audio (plus Google AI Studio TTS if available) and muxes onto silent MP4."""
    used_seed = seed if seed is not None else random.randint(1, 2**31 - 1)
    theme = detect_scene_theme(prompt, audio_prompt)
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    audio_label = f"Procedural {theme.title()} Soundscape DSP (44.1kHz)"

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        in_mp4 = tmp_path / "silent.mp4"
        wav_path = tmp_path / "audio.wav"
        tts_path = tmp_path / "tts.wav"
        out_mp4 = tmp_path / "muxed.mp4"

        in_mp4.write_bytes(silent_mp4)
        _synthesize_synchronized_audio_wav(wav_path, theme, float(duration_seconds), used_seed)

        has_tts = False
        if narration_script and has_google_ai_studio_key():
            try:
                tts_bytes, tts_label = gemini_generate_tts_wav(narration_script)
                tts_path.write_bytes(tts_bytes)
                has_tts = True
                audio_label = f"{tts_label} + Soundscape"
            except Exception as tts_exc:
                print(f"[Notice] Google AI Studio TTS mux skipped: {tts_exc}")

        cmd = [ffmpeg_exe, "-y", "-i", str(in_mp4), "-i", str(wav_path)]
        if has_tts:
            cmd.extend([
                "-i",
                str(tts_path),
                "-filter_complex",
                "[1:a]volume=0.22[amb];[2:a]volume=1.0[vox];[amb][vox]amix=inputs=2:duration=first:dropout_transition=0.2[aout]",
                "-map",
                "0:v",
                "-map",
                "[aout]",
            ])
        cmd.extend([
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ])
        res = subprocess.run(cmd, capture_output=True, timeout=60)
        if res.returncode != 0:
            err_txt = res.stderr.decode("utf-8", errors="replace")[-400:]
            raise RuntimeError(f"FFmpeg audio muxing failed: {err_txt}")

        return out_mp4.read_bytes(), audio_label
