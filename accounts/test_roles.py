from io import StringIO

from django.contrib.auth.models import Group, Permission, User
from django.core.management import call_command, CommandError
from django.test import TestCase


class SetRoleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("member")

    def set_role(self, role, username="member"):
        call_command("set_role", username, role, stdout=StringIO())

    def studio_status(self, user=None):
        self.client.force_login(User.objects.get(pk=(user or self.user).pk))
        return self.client.get("/studio/").status_code

    def is_teacher(self, user=None):
        return User.objects.get(pk=(user or self.user).pk).has_perm("courses.change_lesson")

    def test_promote_and_demote_are_repeatable(self):
        self.assertEqual(self.studio_status(), 403)
        for _ in range(2):
            self.set_role("teacher")
        self.assertEqual(self.studio_status(), 200)
        self.assertContains(self.client.get("/"), "member · Teacher")
        for _ in range(2):
            self.set_role("learner")
        self.assertEqual(self.studio_status(), 403)

    def test_other_permissions_and_flags_are_untouched(self):
        other = Permission.objects.get(content_type__app_label="courses", codename="view_course")
        self.user.user_permissions.add(other)
        self.set_role("teacher")
        self.set_role("learner")
        self.assertEqual(list(self.user.user_permissions.all()), [other])
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_staff or self.user.is_superuser)

    def test_demotion_fails_when_rights_come_from_elsewhere(self):
        group = Group.objects.create(name="editors")
        group.permissions.add(Permission.objects.get(
            content_type__app_label="courses", codename="change_lesson"))
        self.user.groups.add(group)
        self.set_role("teacher")
        with self.assertRaisesMessage(CommandError, "still grants"):
            self.set_role("learner")
        self.assertEqual(self.user.user_permissions.count(), 1)
        admin = User.objects.create_superuser("boss", password=None)
        with self.assertRaises(CommandError):
            self.set_role("learner", "boss")
        self.assertTrue(self.is_teacher(admin))

    def test_rejects_unknown_user_role_and_inactive_teacher(self):
        for username, role in [("nobody", "teacher"), ("member", "admin")]:
            with self.subTest(username=username, role=role), self.assertRaises(CommandError):
                self.set_role(role, username)
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        with self.assertRaisesMessage(CommandError, "Activate"):
            self.set_role("teacher")
        self.assertFalse(self.user.user_permissions.exists())
