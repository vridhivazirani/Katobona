from typing import Literal
import uuid

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    current_level: str | None = Field(default=None, max_length=32)


class PreferencesUpdateRequest(BaseModel):
    show_furigana: bool | None = None
    show_romaji: bool | None = None
    explanation_language: str | None = Field(default=None, max_length=16)
    daily_goal_minutes: int | None = Field(default=None, ge=10, le=300)
    target_jlpt_level: str | None = Field(default=None, max_length=16)
    current_lesson_number: int | None = Field(default=None, ge=0, le=12)
    ai_tutor_level: Literal["beginner", "elementary", "intermediate"] | None = None


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class PageVerifyRequest(BaseModel):
    ocr_text: str | None = None
    book_page_label: str | None = None
    verification_status: Literal["needs_verification", "verified", "flagged"]
    verification_notes: str | None = None


class OCRPagesRequest(BaseModel):
    page_numbers: list[int] = Field(min_length=1, max_length=30)
    dpi: int = Field(default=220, ge=120, le=350)
    force_reprocess: bool = False


class SectionProgressRequest(BaseModel):
    section_key: str
    completed: bool = True


class BookmarkCreateRequest(BaseModel):
    item_type: Literal["lesson", "vocabulary", "grammar", "kanji", "content"]
    item_id: uuid.UUID
    label: str = Field(max_length=255)
    note: str | None = None


class VocabListCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=255)


class VocabFlagRequest(BaseModel):
    is_difficult: bool | None = None
    is_bookmarked: bool | None = None


class VocabReviewSubmitRequest(BaseModel):
    vocabulary_id: uuid.UUID
    is_correct: bool
    response_time_ms: int | None = Field(default=None, ge=0, le=120000)
    confidence: int | None = Field(default=None, ge=1, le=5)
    mode: str = "flashcards"


class GrammarReviewSubmitRequest(BaseModel):
    grammar_point_id: uuid.UUID
    is_correct: bool
    response_time_ms: int | None = Field(default=None, ge=0, le=120000)
    confidence: int | None = Field(default=None, ge=1, le=5)


class KanjiPracticeSubmitRequest(BaseModel):
    kanji_id: uuid.UUID
    practice_type: Literal["recognition", "writing"]
    is_correct: bool
    response_time_ms: int | None = Field(default=None, ge=0, le=120000)
    confidence: int | None = Field(default=None, ge=1, le=5)


class ExerciseAnswerSubmitRequest(BaseModel):
    question_id: uuid.UUID
    submitted_answer: str
    response_time_ms: int | None = Field(default=None, ge=0, le=300000)


class ReviewSubmitRequest(BaseModel):
    review_id: uuid.UUID
    is_correct: bool
    response_time_ms: int | None = Field(default=None, ge=0, le=120000)
    confidence: int | None = Field(default=None, ge=1, le=5)


class StudyPlanUpdateRequest(BaseModel):
    daily_target_minutes: int | None = Field(default=None, ge=10, le=360)
    study_days: list[str] | None = None
    target_jlpt_level: str | None = None
    current_lesson_number: int | None = Field(default=None, ge=0, le=12)
    priorities: list[str] | None = None
    vocab_minutes: int | None = Field(default=None, ge=0, le=180)
    lesson_minutes: int | None = Field(default=None, ge=0, le=180)
    grammar_minutes: int | None = Field(default=None, ge=0, le=180)
    exercise_minutes: int | None = Field(default=None, ge=0, le=180)
    listening_speaking_minutes: int | None = Field(default=None, ge=0, le=180)


class StudySessionCreateRequest(BaseModel):
    lesson_id: uuid.UUID | None = None
    activity_type: Literal["lesson", "vocabulary", "grammar", "kanji", "practice", "listening", "speaking", "revision", "ai_sensei"]
    duration_seconds: int = Field(ge=5, le=14400)
    items_reviewed: int = Field(default=0, ge=0)
    accuracy_percent: float | None = Field(default=None, ge=0, le=100)
    summary: str | None = Field(default=None, max_length=255)


class SenseiChatRequest(BaseModel):
    mode: Literal["explain", "ask", "conversation", "test_me", "correct_me"] = "ask"
    message: str = Field(min_length=1, max_length=4000)
    lesson_id: uuid.UUID | None = None
    conversation_id: uuid.UUID | None = None


class SpeakingAttemptRequest(BaseModel):
    lesson_id: uuid.UUID | None = None
    prompt_jp: str
    transcript_jp: str
    duration_seconds: int = Field(default=15, ge=1, le=600)
