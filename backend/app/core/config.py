import os
from pathlib import Path
from pydantic import BaseModel
from dotenv import load_dotenv

# Root directory is two levels up from backend/app/core
ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
ENV_PATH = ROOT_DIR / ".env"

load_dotenv(dotenv_path=ENV_PATH)


class Settings(BaseModel):
    HUGGINGFACE_API_KEY: str = os.getenv("HUGGINGFACE_API_KEY", "")
    HF_REASONING_MODEL: str = os.getenv("HF_REASONING_MODEL", "Qwen/Qwen2.5-72B-Instruct")
    HF_FALLBACK_MODEL: str = os.getenv("HF_FALLBACK_MODEL", "meta-llama/Llama-3.3-70B-Instruct")
    AI_HORDE_API_KEY: str = os.getenv("AI_HORDE_API_KEY", "0000000000")

    # Google AI Studio Configuration
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_TEXT_MODEL: str = os.getenv("GEMINI_TEXT_MODEL", "gemini-2.5-flash")
    GEMINI_IMAGE_MODEL: str = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
    GEMINI_VIDEO_MODEL: str = os.getenv("GEMINI_VIDEO_MODEL", "veo-3.1-generate-preview")
    GEMINI_TTS_MODEL: str = os.getenv("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")

    DATA_DIR: Path = ROOT_DIR / "data" / "pyqs"
    UPLOADS_DIR: Path = ROOT_DIR / "data" / "uploads"
    GENERATED_IMAGES_DIR: Path = ROOT_DIR / "data" / "generated_images"
    GENERATED_VIDEOS_DIR: Path = ROOT_DIR / "data" / "generated_videos"


settings = Settings()
settings.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
settings.GENERATED_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
settings.GENERATED_VIDEOS_DIR.mkdir(parents=True, exist_ok=True)


def save_gemini_api_key(api_key: str) -> None:
    """Updates runtime settings and persists GEMINI_API_KEY cleanly to .env."""
    clean_key = (api_key or "").strip()
    settings.GEMINI_API_KEY = clean_key
    os.environ["GEMINI_API_KEY"] = clean_key

    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    updated = False
    new_lines = []
    for line in lines:
        if line.strip().startswith("GEMINI_API_KEY="):
            new_lines.append(f"GEMINI_API_KEY={clean_key}")
            updated = True
        else:
            new_lines.append(line)
    if not updated:
        new_lines.append(f"GEMINI_API_KEY={clean_key}")

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
