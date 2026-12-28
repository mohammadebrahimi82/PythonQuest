from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from courses.services import visible
from courses.blanks import grade_blanks
from courses.question_types import DIRECT_KINDS, GAP_KINDS, QuestionKind, grade_direct
from rewards.services import award_completion
from .runner import grade_program
from .models import Attempt, Completion


@transaction.atomic
def submit_quiz(learner, lesson_id, answers):
    """Map question IDs to choice IDs, ordered blank answers or Python source."""
    if not learner.is_authenticated or not learner.is_active:
        raise PermissionDenied
    lesson = get_object_or_404(visible(), pk=lesson_id)
    questions = list(lesson.questions.all())
    if (not isinstance(answers, dict) or not questions
            or any(type(k) is not int for k in answers)
            or set(answers) != {q.pk for q in questions}):
        raise ValidationError("Answer every question exactly once.")
    answers = answers.copy()
    score = total = 0
    for q in questions:
        if q.kind in DIRECT_KINDS:
            score += int(grade_direct(q, answers[q.pk]))
            total += 1
            continue
        if q.kind in GAP_KINDS:
            marks = grade_blanks(q, answers[q.pk])
            score += sum(marks)
            total += len(marks)
            continue
        if q.kind == QuestionKind.CODING:
            program = grade_program(answers[q.pk], q.spec["tests"])
            answers[q.pk] = program
            score += int(program["passed"] == program["total"])
            total += 1
            continue
        if q.kind != QuestionKind.MCQ or type(answers[q.pk]) is not int:
            raise ValidationError("Invalid answer type.")
        total += 1
        choice = q.choices.filter(pk=answers[q.pk]).first()
        if choice is None or q.choices.filter(correct=True).count() != 1:
            raise ValidationError("Invalid choice or answer key.")
        score += int(choice.correct)
    attempt = Attempt.objects.create(learner=learner, lesson=lesson, correct=score,
                                     total=total, answers=answers)
    completion, _ = Completion.objects.get_or_create(learner=learner, lesson=lesson)
    return {"attempt_id": attempt.pk, "correct": score, "total": total,
            "xp_added": award_completion(completion)}
