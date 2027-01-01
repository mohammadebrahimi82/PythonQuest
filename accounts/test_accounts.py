from django.contrib.auth.models import User
from django.test import Client, TestCase

PASSWORD = "Sturdy-Pass-4821"


class RegistrationTests(TestCase):
    def register(self, username="newlearner", password=PASSWORD, confirm=None, **extra):
        return self.client.post("/accounts/register/", {
            "username": username, "password1": password,
            "password2": password if confirm is None else confirm, **extra})

    def test_page_is_public_and_linked_from_sign_in(self):
        self.assertContains(self.client.get("/accounts/register/"), "Create a learner account")
        self.assertContains(self.client.get("/accounts/login/"), 'href="/accounts/register/"')

    def test_register_signs_in_a_plain_learner(self):
        response = self.register(is_staff="1", is_superuser="1", user_permissions="1")
        self.assertRedirects(response, "/")
        user = User.objects.get(username="newlearner")
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertFalse(user.has_perm("courses.change_lesson"))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertContains(self.client.get("/"), "newlearner · Learner")
        self.assertEqual(self.client.get("/studio/").status_code, 403)

    def test_account_works_after_sign_out(self):
        self.register()
        self.client.post("/accounts/logout/")
        self.assertEqual(self.client.get("/").status_code, 302)
        response = self.client.post("/accounts/login/",
                                    {"username": "newlearner", "password": PASSWORD})
        self.assertRedirects(response, "/")

    def test_rejects_weak_mismatched_and_duplicate_input(self):
        User.objects.create_user("Taken")
        for data in [dict(password="12345678"), dict(confirm=PASSWORD + "x"),
                     dict(username="taken"), dict(username="")]:
            with self.subTest(data=data):
                self.assertEqual(self.register(**data).status_code, 200)
        self.assertEqual(User.objects.count(), 1)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_signed_in_users_are_sent_home(self):
        self.client.force_login(User.objects.create_user("already"))
        self.assertRedirects(self.register(), "/")
        self.assertEqual(User.objects.count(), 1)

    def test_csrf_is_required(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post("/accounts/register/", {
            "username": "x", "password1": PASSWORD, "password2": PASSWORD})
        self.assertEqual(response.status_code, 403)
