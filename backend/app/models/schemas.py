from typing import List, Dict, Optional, Literal
from pydantic import BaseModel, Field

class SubQuestion(BaseModel):
    sub_id: str = Field(..., description="e.g. 'a' or 'b'")
    marks: int = Field(10, description="Marks allocated, typically 10")
    text: str = Field(..., description="Complete question text")
    blooms_level: str = Field("Understand", description="Remember, Understand, Apply, Analyze, Evaluate")
    key_topics: List[str] = Field(default_factory=list)
    predicted_probability: Optional[float] = Field(None, description="0.0 to 1.0 likelihood")
    rationale: Optional[str] = Field(None, description="Historical trend insight")

class MainQuestion(BaseModel):
    q_num: int = Field(..., description="Question number 1 to 10")
    unit: int = Field(..., description="Module/Unit number 1 to 5")
    total_marks: int = Field(20, description="Sum of sub questions, usually 20")
    sub_questions: List[SubQuestion]

class UnitChoicePair(BaseModel):
    unit: int = Field(..., description="Module/Unit number 1 to 5")
    title: Optional[str] = Field(None, description="Unit topic title")
    question_first: MainQuestion = Field(..., description="e.g. Q1, Q3, Q5, Q7, Q9")
    question_second: MainQuestion = Field(..., description="e.g. Q2, Q4, Q6, Q8, Q10")

class ExamBlueprint(BaseModel):
    subject: str = "Infrastructure Solutions on Cloud"
    course_code: str = "CSE743E01"
    academic_year: str = "2026-2027"
    duration_hours: int = 3
    total_marks: int = 100
    units_count: int = 5
    marks_per_unit: int = 20
    sub_questions_per_main: int = 2
    marks_per_sub_question: int = 10
    choice_rule: str = "Pick either Q1 or Q2, Q3 or Q4, Q5 or Q6, Q7 or Q8, Q9 or Q10. Each question carries 20 marks."
    difficulty: Literal["Foundational", "Standard", "Challenging"] = "Standard"
    blooms_distribution: Dict[str, int] = Field(
        default_factory=lambda: {
            "Remember": 20,
            "Understand": 35,
            "Apply": 30,
            "Analyze": 15
        }
    )
    custom_focus_topics: Optional[List[str]] = Field(default_factory=list)

class MarkingRubricItem(BaseModel):
    step: str
    marks: int
    criteria: str

class QuestionSolution(BaseModel):
    question_ref: str = Field(..., description="e.g. Q1(a)")
    model_answer: str
    key_diagram_points: Optional[str] = None
    rubric: List[MarkingRubricItem]

class ExamPaperResponse(BaseModel):
    id: str
    blueprint: ExamBlueprint
    instructions: List[str]
    unit_pairs: List[UnitChoicePair]
    solutions: Dict[str, QuestionSolution]
    trend_insights: List[Dict[str, str]]
    generated_at: str
    model_engine: str

# Quiz Time Schemas
class QuizQuestion(BaseModel):
    id: int
    type: Literal["mcq", "fill_in_blank", "true_false"]
    question: str
    options: Optional[List[str]] = None  # for mcq
    correct_answer: str  # option text or word for fill-in-the-blank
    explanation: str
    concept_tag: str
    unit_or_section: Optional[str] = "Unit 1"

class QuizResponse(BaseModel):
    quiz_id: str
    title: str
    source_files: List[str]
    total_questions: int
    content_word_count: int
    concept_density: str
    questions: List[QuizQuestion]
    generated_at: str

# Summarizer Schemas
class SummaryConcept(BaseModel):
    term: str
    definition: str
    source_file: str

class SummarySection(BaseModel):
    title: str
    source_files: List[str]
    summary: str
    bullet_points: List[str]

class SummaryDocumentInfo(BaseModel):
    filename: str
    word_count: int
    pages_or_sections: int
    top_topics: List[str]

class SummaryResponse(BaseModel):
    summary_id: str
    title: str
    detail_level: Literal["brief", "detailed", "ultra"]
    custom_focus: Optional[str] = None
    source_files: List[str]
    total_word_count: int
    executive_overview: str
    key_takeaways: List[str]
    sections: List[SummarySection]
    key_concepts: List[SummaryConcept]
    top_themes: List[str]
    documents_analyzed: List[SummaryDocumentInfo]
    model_engine: str
    generated_at: str

# Image Generator Schemas
class GeneratedImageRecord(BaseModel):
    image_id: str
    prompt: str
    negative_prompt: Optional[str] = None
    style: str
    aspect_ratio: str
    width: int
    height: int
    model_used: str
    provider: str
    seed: Optional[str] = None
    image_url: str
    filename: str
    generation_seconds: float
    source_files: List[str] = []
    grounded_topic: Optional[str] = None
    created_at: str

class ImageGalleryResponse(BaseModel):
    images: List[GeneratedImageRecord]

class ImageGenerationJobStatus(BaseModel):
    job_id: str
    status: Literal["queued", "processing", "finalizing", "completed", "failed", "cancelled"]
    progress_percent: int
    stage_label: str
    queue_position: Optional[int] = None
    wait_time_seconds: Optional[int] = None
    eligible_workers: Optional[int] = None
    elapsed_seconds: float = 0.0
    result: Optional[GeneratedImageRecord] = None
    error: Optional[str] = None

# Video Generator Schemas
class GeneratedVideoRecord(BaseModel):
    video_id: str
    prompt: str
    audio_prompt: Optional[str] = None
    has_audio: bool = True
    duration_seconds: int
    aspect_ratio: str
    width: int
    height: int
    video_model: str
    audio_model: Optional[str] = None
    seed: Optional[str] = None
    video_url: str
    filename: str
    generation_seconds: float
    note: Optional[str] = None
    source_files: List[str] = []
    grounded_topic: Optional[str] = None
    narration_script: Optional[str] = None
    created_at: str

class VideoGalleryResponse(BaseModel):
    videos: List[GeneratedVideoRecord]

class VideoGenerationJobStatus(BaseModel):
    job_id: str
    status: Literal["queued", "rendering_video", "synthesizing_audio", "finalizing", "completed", "failed", "cancelled"]
    progress_percent: int
    stage_label: str
    elapsed_seconds: float = 0.0
    result: Optional[GeneratedVideoRecord] = None
    error: Optional[str] = None




