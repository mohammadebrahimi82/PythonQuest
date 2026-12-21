from ai_core.cache import cached_text
from django.shortcuts import get_object_or_404
from learning.models import Attempt
from courses.services import get_lesson


def explain(learner, lesson_id, *, attempt_id=None, question_id=None):
    """Offline stub. Keep the result shape when adding the real provider."""
    lesson = get_lesson(lesson_id)
    if attempt_id is None and question_id is None:
        return {"source": "fallback", "text": "Trace the example one line at a time."}
    attempt = get_object_or_404(Attempt, learner=learner, lesson_id=lesson["id"], pk=attempt_id)
    question = get_object_or_404(attempt.lesson.questions, pk=question_id)
    if str(question.pk) not in attempt.answers:
        from django.http import Http404
        raise Http404
    return {"source": "fallback", "text": cached_text(
        {"mode": "reviewed-fallback", "text": question.explanation}, lambda: question.explanation)}
