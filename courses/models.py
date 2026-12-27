from django.conf import settings
from django.db import models

from .question_types import QuestionKind, validate_spec


class Course(models.Model):
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    title = models.CharField(max_length=120)
    published = models.BooleanField(default=False)


class Lesson(models.Model):
    course = models.ForeignKey(Course, related_name="lessons", on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    content = models.TextField()
    difficulty = models.PositiveSmallIntegerField(default=1)
    position = models.PositiveIntegerField()
    published = models.BooleanField(default=False)

    class Meta:
        ordering = ["course_id", "position"]
        constraints = [models.UniqueConstraint(fields=["course", "position"], name="lesson_slot")]


class Question(models.Model):
    kind = models.CharField(max_length=20, choices=QuestionKind.choices,
                            default=QuestionKind.MCQ, db_default="MCQ")
    spec = models.JSONField(default=dict, db_default={}, blank=True)
    lesson = models.ForeignKey(Lesson, related_name="questions", on_delete=models.CASCADE)
    prompt = models.TextField()
    explanation = models.TextField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(kind__in=QuestionKind.values), name="valid_question_kind"),
            models.CheckConstraint(
                condition=(models.Q(kind=QuestionKind.MCQ, spec={}) |
                           (~models.Q(kind=QuestionKind.MCQ) & ~models.Q(spec={}))),
                name="question_spec_matches_kind"),
        ]

    def clean(self):
        super().clean()
        validate_spec(self.kind, self.spec)

    def save(self, *args, **kwargs):
        # Model.save does not normally call clean. Validate direct ORM creates too.
        validate_spec(self.kind, self.spec)
        return super().save(*args, **kwargs)


class Choice(models.Model):
    question = models.ForeignKey(Question, related_name="choices", on_delete=models.CASCADE)
    text = models.CharField(max_length=240)
    correct = models.BooleanField(default=False)
