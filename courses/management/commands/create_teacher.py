import secrets

from django.contrib.auth.models import Permission, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Create a new local teacher with a random password. Never modify existing accounts."

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, username, **options):
        if User.objects.filter(username=username).exists():
            raise CommandError("That username already exists. Choose a new name.")
        password = secrets.token_urlsafe(15)
        teacher = User(username=username)
        teacher.set_password(password)
        teacher.full_clean()
        teacher.save()
        teacher.user_permissions.add(Permission.objects.get(
            content_type__app_label="courses", codename="change_lesson"))
        self.stdout.write(f"Teacher {username} password: {password}")
