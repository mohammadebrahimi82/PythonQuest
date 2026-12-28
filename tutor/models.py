from django.conf import settings
from django.db import models


class Conversation(models.Model):
    learner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    lesson = models.ForeignKey("courses.Lesson", null=True, on_delete=models.CASCADE)
    question = models.ForeignKey("courses.Question", null=True, on_delete=models.CASCADE)
    attempt = models.ForeignKey("learning.Attempt", null=True, on_delete=models.CASCADE)
    debug_run = models.JSONField(default=dict, blank=True)
    title = models.CharField(max_length=80)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated", "-pk"]
        indexes = [models.Index(fields=["learner", "-updated"])]


class Turn(models.Model):
    conversation = models.ForeignKey(Conversation, related_name="turns", on_delete=models.CASCADE)
    message = models.TextField()
    reply = models.TextField()
    source = models.CharField(max_length=12)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["pk"]
