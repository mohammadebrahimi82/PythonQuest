from django.conf import settings
from django.db import models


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
    lesson = models.ForeignKey(Lesson, related_name="questions", on_delete=models.CASCADE)
    prompt = models.TextField()
    explanation = models.TextField()


class Choice(models.Model):
    question = models.ForeignKey(Question, related_name="choices", on_delete=models.CASCADE)
    text = models.CharField(max_length=240)
    correct = models.BooleanField(default=False)
