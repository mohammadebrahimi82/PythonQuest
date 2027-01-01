"""Give or remove the teacher role on an existing account. Server-side only."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

TEACHER_PERMISSION = "courses.change_lesson"


class Command(BaseCommand):
    help = "Set an existing account to teacher or learner. Courses and history are kept."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("role", choices=("teacher", "learner"))

    @transaction.atomic
    def handle(self, *args, **options):
        users = get_user_model().objects
        user = users.select_for_update().filter(username=options["username"]).first()
        if user is None:
            raise CommandError("No account has that username.")
        role = options["role"]
        if role == "teacher" and not user.is_active:
            raise CommandError("Activate the account before making it a teacher.")
        app_label, codename = TEACHER_PERMISSION.split(".")
        permission = Permission.objects.get(content_type__app_label=app_label, codename=codename)
        if role == "teacher":
            user.user_permissions.add(permission)
        else:
            user.user_permissions.remove(permission)
            # Reload to drop Django's permission cache. A superuser or group can still grant it.
            if users.get(pk=user.pk).has_perm(TEACHER_PERMISSION):
                raise CommandError("A superuser status or group still grants teacher rights. "
                                   "No changes were made.")
        self.stdout.write(f"{user.get_username()} is now a {role}.")
