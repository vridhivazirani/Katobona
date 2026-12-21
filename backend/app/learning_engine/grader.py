from dataclasses import dataclass
import re
import unicodedata

from app.models.practice import ExerciseQuestion


PUNCT_RE = re.compile(r"[\s。、.,!！?？「」『』()（）・~～\-]+")


def normalize_answer(value: str) -> str:
    text = unicodedata.normalize("NFKC", value or "").strip().lower()
    return PUNCT_RE.sub("", text)


@dataclass
class GradeResult:
    is_correct: bool
    score_percent: float
    correct_answer: str
    explanation: str
    concept_tag: str | None
    feedback: str


def grade_question_answer(question: ExerciseQuestion, submitted_answer: str) -> GradeResult:
    norm_sub = normalize_answer(submitted_answer)
    accepted = [question.correct_answer]
    if question.accepted_answers:
        accepted.extend(str(a) for a in question.accepted_answers)

    norm_accepted = {normalize_answer(a) for a in accepted if a}
    is_correct = bool(norm_sub) and norm_sub in norm_accepted

    if is_correct:
        feedback = f"Correct! {question.explanation}"
    else:
        concept_str = f" (Concept: {question.concept_tag})" if question.concept_tag else ""
        feedback = (
            f"Not quite{concept_str}. The expected answer is 「{question.correct_answer}」. "
            f"Why: {question.explanation}"
        )

    return GradeResult(
        is_correct=is_correct,
        score_percent=100.0 if is_correct else 0.0,
        correct_answer=question.correct_answer,
        explanation=question.explanation,
        concept_tag=question.concept_tag,
        feedback=feedback,
    )
