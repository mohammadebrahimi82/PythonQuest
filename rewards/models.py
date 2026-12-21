from django.db import models


class LessonAward(models.Model):
    completion = models.OneToOneField("learning.Completion", on_delete=models.CASCADE)
    xp = models.PositiveIntegerField(default=10)
