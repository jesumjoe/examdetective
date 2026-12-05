import os
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional, Literal
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.config import save_gemini_api_key, settings
from app.models.schemas import (
    ExamBlueprint,
    ExamPaperResponse,
    GeneratedImageRecord,
    GeneratedVideoRecord,
    ImageGalleryResponse,
    ImageGenerationJobStatus,
    QuizResponse,
    SummaryResponse,
    VideoGalleryResponse,
    VideoGenerationJobStatus,
)
from app.parsers.pyq_parser import PYQParser
from app.detective.engine import DetectiveEngine
from app.generator.agent import ExamGeneratorAgent
from app.quiz.generator import QuizGenerator
from app.summarizer.engine import DocumentSummarizer
from app.imggen.generator import PromptImageGenerator
from app.utils.google_ai_studio import generate_text as gemini_generate_text, has_google_ai_studio_key
from app.utils.study_grounding import ground_image_prompt, ground_video_brief
from app.videogen.generator import PromptVideoGenerator

app = FastAPI(
    title="ExamDetective API",
    description="Multimodal Exam Question Paper Predictor powered by Hugging Face",
    version="1.0.0"
)

# Enable CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class GenerateRequest(BaseModel):
    selected_files: List[str]
    subject: Optional[str] = "Subject"
    course_code: Optional[str] = "COURSE101"
    blueprint: Optional[ExamBlueprint] = None

class QuizGenerateRequest(BaseModel):
    selected_files: List[str]

class SummarizeRequest(BaseModel):
    selected_files: List[str]
    detail_level: Literal["brief", "detailed", "ultra"] = "brief"
    custom_focus: Optional[str] = None

class ImageGenerateRequest(BaseModel):
    prompt: str = ""
    style: Literal["natural", "photorealistic", "illustration", "diagram", "anime"] = "natural"
    aspect_ratio: Literal["square", "landscape", "portrait"] = "square"
    negative_prompt: Optional[str] = None
    steps: int = 22
    seed: Optional[str] = None
    selected_files: List[str] = []


class VideoGenerateRequest(BaseModel):
    prompt: str = ""
    audio_prompt: Optional[str] = None
    include_audio: bool = True
    aspect_ratio: Literal["landscape", "square", "portrait"] = "landscape"
    duration_seconds: Optional[int] = None
    negative_prompt: Optional[str] = None
    audio_negative_prompt: Optional[str] = None
    seed: Optional[str] = None
    selected_files: List[str] = []


class GoogleAIStudioKeyRequest(BaseModel):
    api_key: str
    verify: bool = True


class StudyGroundPromptRequest(BaseModel):
    mode: Literal["image", "video"]
    prompt: str = ""
    audio_prompt: Optional[str] = None
    selected_files: List[str] = []
    style: str = "diagram"
    duration_seconds: Optional[int] = None


def _masked_gemini_key() -> Optional[str]:
    key = (settings.GEMINI_API_KEY or "").strip()
    if len(key) < 8:
        return None
    return f"{key[:4]}...{key[-4:]}"


@app.get("/api/health")
def health_check():
    has_hf_token = bool(settings.HUGGINGFACE_API_KEY and settings.HUGGINGFACE_API_KEY != "your_huggingface_token_here")
    return {
        "status": "healthy",
        "huggingface_connected": has_hf_token,
        "google_ai_studio_connected": has_google_ai_studio_key(),
        "gemini_key_preview": _masked_gemini_key(),
        "active_model": settings.GEMINI_TEXT_MODEL if has_google_ai_studio_key() else settings.HF_REASONING_MODEL,
        "gemini_image_model": settings.GEMINI_IMAGE_MODEL,
        "gemini_video_model": settings.GEMINI_VIDEO_MODEL,
    }


@app.get("/api/settings/google-ai-studio")
def get_google_ai_studio_status():
    return {
        "connected": has_google_ai_studio_key(),
        "key_preview": _masked_gemini_key(),
        "text_model": settings.GEMINI_TEXT_MODEL,
        "image_model": settings.GEMINI_IMAGE_MODEL,
        "video_model": settings.GEMINI_VIDEO_MODEL,
        "tts_model": settings.GEMINI_TTS_MODEL,
    }


@app.post("/api/settings/google-ai-studio")
def update_google_ai_studio_key(req: GoogleAIStudioKeyRequest):
    clean_key = (req.api_key or "").strip()
    prev_key = settings.GEMINI_API_KEY
    save_gemini_api_key(clean_key)

    if clean_key and req.verify:
        try:
            _ = gemini_generate_text("Reply with the single word OK.", temperature=0.0)
        except Exception as exc:
            save_gemini_api_key(prev_key)
            raise HTTPException(status_code=400, detail=f"Google AI Studio key verification failed: {exc}")

    return get_google_ai_studio_status()


@app.post("/api/study/ground-prompt")
def preview_study_grounded_prompt(req: StudyGroundPromptRequest):
    if not req.selected_files and not req.prompt.strip():
        raise HTTPException(status_code=400, detail="Select study files or enter a topic prompt first.")

    if req.mode == "image":
        vprompt, source_names, gtopic = ground_image_prompt(
            req.prompt, req.selected_files, style=req.style
        )
        return {
            "prompt": vprompt,
            "source_files": source_names,
            "grounded_topic": gtopic,
            "powered_by": f"Google AI Studio ({settings.GEMINI_TEXT_MODEL})" if has_google_ai_studio_key() else "Local Study Extractor",
        }

    brief = ground_video_brief(
        req.prompt,
        req.audio_prompt,
        req.selected_files,
        include_audio=True,
        duration_seconds=req.duration_seconds,
    )
    return {
        "prompt": brief["visual_prompt"],
        "audio_prompt": brief["audio_prompt"],
        "narration_script": brief["narration_script"],
        "source_files": brief["source_files"],
        "grounded_topic": brief["grounded_topic"],
        "powered_by": f"Google AI Studio ({settings.GEMINI_TEXT_MODEL})" if has_google_ai_studio_key() else "Local Study Extractor",
    }

@app.get("/api/files")
def get_uploaded_files():
    """
    Returns all uploaded past question papers.
    """
    uploads_dir = settings.UPLOADS_DIR
    files = []
    
    if uploads_dir.exists():
        for f in uploads_dir.glob("*.*"):
            ext = f.suffix.lower()
            if ext in [".md", ".pdf", ".txt", ".dat", ".pptx", ".ppt", ".docx"]:
                if ext in [".pptx", ".ppt", ".docx"]:
                    detected_subject = "Lecture Notes / Slides"
                    detected_year = "Study Material"
                    q_count = 0
                else:
                    # Quick scan of year and subject
                    try:
                        meta = PYQParser.parse_file(f)
                        detected_subject = meta.get("subject", "General Subject")
                        detected_year = meta.get("year", "Unknown")
                        q_count = len(meta.get("questions", []))
                    except Exception:
                        detected_subject = "Custom Paper"
                        detected_year = "Unknown"
                        q_count = 0

                files.append({
                    "filename": f.name,
                    "path": str(f),
                    "size_kb": round(f.stat().st_size / 1024, 1),
                    "extension": ext,
                    "detected_subject": detected_subject,
                    "detected_year": detected_year,
                    "questions_found": q_count
                })

    return {"files": files}

@app.post("/api/upload")
async def upload_pyq(file: UploadFile = File(...)):
    """
    Uploads a past question paper file (.pdf, .dat, .md, .txt).
    """
    target_dir = settings.UPLOADS_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    dest_file = target_dir / file.filename
    with open(dest_file, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    return {
        "message": f"Successfully uploaded {file.filename}",
        "filename": file.filename,
        "size_bytes": dest_file.stat().st_size
    }

@app.delete("/api/files/{filename}")
def delete_file(filename: str):
    """
    Deletes an uploaded file.
    """
    file_path = settings.UPLOADS_DIR / filename
    if file_path.exists():
        file_path.unlink()
        return {"message": f"Deleted {filename}"}
    raise HTTPException(status_code=404, detail="File not found")

@app.post("/api/generate", response_model=ExamPaperResponse)
def generate_predicted_exam(req: GenerateRequest):
    """
    Generates the upcoming exam question paper based purely on user-selected question papers.
    """
    if not req.selected_files:
        raise HTTPException(status_code=400, detail="Please select at least one question paper file.")

    parsed_papers = []
    detected_subject = req.subject or "Subject"
    detected_code = req.course_code or "COURSE101"

    for fpath_str in req.selected_files:
        p = Path(fpath_str)
        if p.exists() and p.suffix.lower() in [".md", ".pdf", ".txt", ".dat"]:
            parsed = PYQParser.parse_file(p)
            parsed_papers.append(parsed)
            if parsed.get("subject") and parsed.get("subject") != "Subject":
                detected_subject = parsed["subject"]

    if not parsed_papers:
        raise HTTPException(status_code=400, detail="Could not parse any questions from the selected files.")

    insights = DetectiveEngine.analyze_papers(parsed_papers)

    blueprint = req.blueprint
    if not blueprint:
        blueprint = ExamBlueprint(
            subject=detected_subject,
            course_code=detected_code,
            total_marks=100,
            units_count=5,
            marks_per_unit=20,
            sub_questions_per_main=2,
            marks_per_sub_question=10,
            choice_rule="Answer ONE full question from each unit (5 x 20 = 100 Marks)",
            difficulty="Standard"
        )

    exam_paper = ExamGeneratorAgent.generate_exam_paper(
        blueprint=blueprint,
        historical_analysis=insights,
        parsed_papers=parsed_papers
    )

    return exam_paper

@app.post("/api/quiz/generate", response_model=QuizResponse)
def generate_quiz(req: QuizGenerateRequest):
    """
    Generates an interactive study quiz (MCQs, Fill-in-the-blanks, True/False)
    dynamically scaled purely based on the uploaded notes' content density.
    """
    if not req.selected_files:
        raise HTTPException(status_code=400, detail="Please select at least one study material or note file.")

    quiz = QuizGenerator.generate_quiz_from_files(req.selected_files)
    return quiz

@app.post("/api/summarize", response_model=SummaryResponse)
def summarize_documents(req: SummarizeRequest):
    """
    Compiles multiple uploaded study materials into a unified brief or detailed summary.
    """
    if not req.selected_files:
        raise HTTPException(status_code=400, detail="Please select at least one file to summarize.")

    try:
        return DocumentSummarizer.summarize_files(
            file_paths=req.selected_files,
            detail_level=req.detail_level,
            custom_focus=req.custom_focus
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/images/generate", response_model=GeneratedImageRecord)
def generate_prompt_image(req: ImageGenerateRequest):
    """
    Generates an image from a text prompt and/or linked study materials.
    """
    if not req.prompt.strip() and not req.selected_files:
        raise HTTPException(status_code=400, detail="Please enter an image prompt or select study files.")

    try:
        return PromptImageGenerator.generate_image(
            prompt=req.prompt,
            style=req.style,
            aspect_ratio=req.aspect_ratio,
            negative_prompt=req.negative_prompt,
            steps=req.steps,
            seed=req.seed,
            selected_files=req.selected_files,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

@app.post("/api/images/jobs", response_model=ImageGenerationJobStatus)
def start_image_generation_job(req: ImageGenerateRequest):
    """
    Starts an asynchronous image generation job and returns a job_id for live progress tracking.
    """
    if not req.prompt.strip() and not req.selected_files:
        raise HTTPException(status_code=400, detail="Please enter an image prompt or select study files.")

    try:
        return PromptImageGenerator.start_job(
            prompt=req.prompt,
            style=req.style,
            aspect_ratio=req.aspect_ratio,
            negative_prompt=req.negative_prompt,
            steps=req.steps,
            seed=req.seed,
            selected_files=req.selected_files,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/images/jobs/{job_id}", response_model=ImageGenerationJobStatus)
def get_image_generation_job(job_id: str):
    """
    Returns live progress percentage, stage, queue position, ETA, and result when ready.
    """
    status = PromptImageGenerator.get_job_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail="Generation job not found")
    return status

@app.delete("/api/images/jobs/{job_id}")
def cancel_image_generation_job(job_id: str):
    """
    Cancels an active image generation job cleanly.
    """
    if PromptImageGenerator.cancel_job(job_id):
        return {"message": f"Cancelled {job_id}"}
    raise HTTPException(status_code=404, detail="Generation job not found")

@app.get("/api/images", response_model=ImageGalleryResponse)
def list_generated_images():
    """
    Lists previously generated images persisted locally.
    """
    return ImageGalleryResponse(images=PromptImageGenerator.list_images())

@app.get("/api/images/file/{filename}")
def serve_generated_image(filename: str):
    """
    Serves a generated image file from the local image storage directory.
    """
    base_dir = settings.GENERATED_IMAGES_DIR.resolve()
    target = (base_dir / filename).resolve()
    if target.parent != base_dir or not target.exists():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(path=str(target))

@app.delete("/api/images/{image_id}")
def delete_generated_image(image_id: str):
    """
    Deletes a generated image and its metadata sidecar.
    """
    if PromptImageGenerator.delete_image(image_id):
        return {"message": f"Deleted {image_id}"}
    raise HTTPException(status_code=404, detail="Image not found")

@app.post("/api/videos/jobs", response_model=VideoGenerationJobStatus)
def start_video_generation_job(request: VideoGenerateRequest):
    """
    Starts a background video + synchronized audio generation job and returns its job ID
    so the UI can poll live progress cleanly.
    """
    try:
        return PromptVideoGenerator.start_job(
            prompt=request.prompt,
            audio_prompt=request.audio_prompt,
            include_audio=request.include_audio,
            aspect_ratio=request.aspect_ratio,
            duration_seconds=request.duration_seconds,
            negative_prompt=request.negative_prompt,
            audio_negative_prompt=request.audio_negative_prompt,
            seed=request.seed,
            selected_files=request.selected_files,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/videos/jobs/{job_id}", response_model=VideoGenerationJobStatus)
def get_video_generation_job(job_id: str):
    """
    Returns live progress percentage, stage label, elapsed time, and video result when ready.
    """
    status = PromptVideoGenerator.get_job_status(job_id)
    if not status:
        raise HTTPException(status_code=404, detail="Video generation job not found")
    return status

@app.delete("/api/videos/jobs/{job_id}")
def cancel_video_generation_job(job_id: str):
    """
    Cancels an active video generation job cleanly.
    """
    if PromptVideoGenerator.cancel_job(job_id):
        return {"message": f"Cancelled {job_id}"}
    raise HTTPException(status_code=404, detail="Video generation job not found")

@app.get("/api/videos", response_model=VideoGalleryResponse)
def list_generated_videos():
    """
    Lists previously generated videos persisted locally.
    """
    return VideoGalleryResponse(videos=PromptVideoGenerator.list_videos())

@app.get("/api/videos/file/{filename}")
def serve_generated_video(filename: str):
    """
    Serves a generated MP4 video file from the local video storage directory.
    """
    base_dir = settings.GENERATED_VIDEOS_DIR.resolve()
    target = (base_dir / filename).resolve()
    if target.parent != base_dir or not target.exists():
        raise HTTPException(status_code=404, detail="Video not found")
    return FileResponse(path=str(target), media_type="video/mp4")

@app.delete("/api/videos/{video_id}")
def delete_generated_video(video_id: str):
    """
    Deletes a generated video and its metadata sidecar.
    """
    if PromptVideoGenerator.delete_video(video_id):
        return {"message": f"Deleted {video_id}"}
    raise HTTPException(status_code=404, detail="Video not found")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
