import secrets
from django.contrib.auth.models import User, Permission
from django.core.management.base import BaseCommand
from django.db import transaction
from courses.models import Course, Lesson, Question
from courses.services import publish_lesson


class Command(BaseCommand):
    help = "Create local sample data. Print a random demo password on first creation."

    @transaction.atomic
    def handle(self, **options):
        teacher, new = User.objects.get_or_create(username="demo-author")
        if new:
            teacher.set_unusable_password()
            teacher.save()
            teacher.user_permissions.add(Permission.objects.get(
                content_type__app_label="courses", codename="change_lesson"))
        learner, new = User.objects.get_or_create(username="demo-learner")
        if new:
            password = secrets.token_urlsafe(10)
            learner.set_password(password)
            learner.save()
            self.stdout.write(f"demo-learner password: {password}")
        # Registration may already have claimed this name on an older D2 database.
        if not teacher.has_perm("courses.change_lesson"):
            self.stderr.write("Skipping sample lessons. Existing demo-author has no teacher access.")
            return
        course, _ = Course.objects.get_or_create(teacher=teacher, title="Python basics",
                                                defaults={"published": True})
        for pos, (title, body, prompt, right, wrong, why) in enumerate([
            ("Variables", "x = 3\nx = x + 2", "What is x now?", "5", "3", "Add two to three."),
            ("Loops", "for i in range(3):\n    print(i)", "Last value printed?", "2", "3",
             "range stops before 3."),
            ("Draft", "print(1)", "Output?", "1", "2", "The literal is 1.")
        ], 1):
            lesson, new = Lesson.objects.get_or_create(course=course, position=pos,
                defaults={"title": title, "content": body})
            if new:
                q = Question.objects.create(lesson=lesson, prompt=prompt, explanation=why)
                q.choices.create(text=wrong)
                q.choices.create(text=right, correct=True)
                if pos < 3:
                    publish_lesson(teacher, lesson.pk)
