from django.conf import settings
from django.db import models


class Attempt(models.Model):
    learner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey("courses.Lesson", on_delete=models.PROTECT)
    submitted_at = models.DateTimeField(auto_now_add=True)
    correct = models.PositiveIntegerField()
    total = models.PositiveIntegerField()
    answers = models.JSONField()


class Completion(models.Model):
    learner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey("courses.Lesson", on_delete=models.PROTECT)
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["learner", "lesson"], name="first_finish")]
