from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from courses.services import visible
from rewards.services import award_completion
from .models import Attempt, Completion


@transaction.atomic
def submit_quiz(learner, lesson_id, answers):
    """answers is a dict of integer question IDs to integer choice IDs."""
    if not learner.is_authenticated or not learner.is_active:
        raise PermissionDenied
    lesson = get_object_or_404(visible(), pk=lesson_id)
    questions = list(lesson.questions.all())
    if (not isinstance(answers, dict) or not questions
            or any(type(k) is not int or type(v) is not int for k, v in answers.items())
            or set(answers) != {q.pk for q in questions}):
        raise ValidationError("Answer every question exactly once.")
    score = 0
    for q in questions:
        choice = q.choices.filter(pk=answers[q.pk]).first()
        if choice is None or q.choices.filter(correct=True).count() != 1:
            raise ValidationError("Invalid choice or answer key.")
        score += int(choice.correct)
    attempt = Attempt.objects.create(learner=learner, lesson=lesson, correct=score,
                                     total=len(questions), answers=answers)
    completion, _ = Completion.objects.get_or_create(learner=learner, lesson=lesson)
    return {"attempt_id": attempt.pk, "correct": score, "total": len(questions),
            "xp_added": award_completion(completion)}
