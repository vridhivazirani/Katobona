from app.models.progress import StudyPlan


def generate_daily_plan_blocks(plan: StudyPlan, due_revisions: int = 0) -> list[dict]:
    """
    Build the learner's actionable daily study blocks from their saved StudyPlan.
    Default is 60 minutes: 10m vocab, 15m lesson, 15m grammar, 10m exercises, 10m listening/speaking.
    """
    blocks = [
        {
            "key": "vocabulary",
            "title": "Vocabulary & Spaced Repetition",
            "minutes": plan.vocab_minutes,
            "href": "/revision" if due_revisions > 0 else "/vocabulary",
            "subtitle": f"{due_revisions} reviews due today" if due_revisions > 0 else f"GENKI I Lesson {plan.current_lesson_number} vocabulary",
        },
        {
            "key": "lesson",
            "title": f"GENKI I Lesson {plan.current_lesson_number}",
            "minutes": plan.lesson_minutes,
            "href": "/library",
            "subtitle": "Dialogue, objectives & verified textbook notes",
        },
        {
            "key": "grammar",
            "title": "Grammar Study & Examples",
            "minutes": plan.grammar_minutes,
            "href": "/grammar",
            "subtitle": "Patterns, formation & comparison lab",
        },
        {
            "key": "exercises",
            "title": "Practice Centre Exercises",
            "minutes": plan.exercise_minutes,
            "href": "/practice",
            "subtitle": "Graded recall, fill-in-the-blank & translation",
        },
        {
            "key": "listening_speaking",
            "title": "Listening & Speaking Lab",
            "minutes": plan.listening_speaking_minutes,
            "href": "/speaking-listening",
            "subtitle": "Audio comprehension & spoken prompts",
        },
    ]
    return [b for b in blocks if b["minutes"] > 0]
