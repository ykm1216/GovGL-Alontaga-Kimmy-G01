from django.test import TestCase
from django.urls import reverse

from .models import CustomUser


def registration_data(**overrides):
    data = {
        "first_name": "Ana",
        "last_name": "Reyes",
        "username": "anareyes",
        "email": "ana@example.com",
        "contact_number": "09171234567",
        "password1": "Strong-pass-2026",
        "password2": "Strong-pass-2026",
    }
    data.update(overrides)
    return data


class RegistrationTests(TestCase):
    def test_sign_up_always_creates_a_patient_even_if_role_is_posted(self):
        response = self.client.post(reverse("register"), registration_data(role="ADMIN"))
        self.assertRedirects(response, reverse("login"))
        user = CustomUser.objects.get(username="anareyes")
        self.assertEqual(user.role, CustomUser.Role.PATIENT)
        self.assertNotEqual(user.password, "Strong-pass-2026")  # stored hashed

    def test_duplicate_email_and_mismatched_passwords_are_rejected(self):
        CustomUser.objects.create_user(
            username="existing", password="Test-password-123", email="ana@example.com"
        )
        response = self.client.post(
            reverse("register"),
            registration_data(email="ANA@example.com", password2="Different-pass-1"),
        )
        form = response.context["form"]
        self.assertIn("email", form.errors)
        self.assertIn("password2", form.errors)
        self.assertFalse(CustomUser.objects.filter(username="anareyes").exists())

    def test_invalid_mobile_number_is_rejected(self):
        response = self.client.post(reverse("register"), registration_data(contact_number="12345"))
        self.assertIn("contact_number", response.context["form"].errors)


class RoleAccessTests(TestCase):
    def setUp(self):
        self.patient = CustomUser.objects.create_user(
            username="pat", password="Test-password-123", email="pat@example.com"
        )
        self.admin = CustomUser.objects.create_user(
            username="adm",
            password="Test-password-123",
            email="adm@example.com",
            role=CustomUser.Role.ADMIN,
        )

    def test_patient_cannot_open_admin_dashboard(self):
        self.client.force_login(self.patient)
        response = self.client.get(reverse("admin_dashboard"))
        self.assertRedirects(response, reverse("dashboard"), target_status_code=302)

    def test_admin_cannot_open_patient_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("patient_dashboard"))
        self.assertRedirects(response, reverse("dashboard"), target_status_code=302)

    def test_profile_update_cannot_change_role(self):
        self.client.force_login(self.patient)
        self.client.post(
            reverse("profile"),
            {
                "first_name": "Pat",
                "last_name": "Cruz",
                "email": "pat@example.com",
                "contact_number": "09171234567",
                "role": "ADMIN",
            },
        )
        self.patient.refresh_from_db()
        self.assertEqual(self.patient.first_name, "Pat")
        self.assertEqual(self.patient.role, CustomUser.Role.PATIENT)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="loginuser", password="Test-password-123", email="login@example.com"
        )

    def test_valid_login_goes_to_dashboard(self):
        response = self.client.post(
            reverse("login"), {"username": "loginuser", "password": "Test-password-123"}
        )
        self.assertRedirects(response, reverse("dashboard"), target_status_code=302)
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_wrong_password_shows_error_and_does_not_log_in(self):
        response = self.client.post(
            reverse("login"), {"username": "loginuser", "password": "wrong-password"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid username or password")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_rejects_get_and_works_with_post(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_ignores_next_url_on_another_site(self):
        response = self.client.post(
            reverse("login") + "?next=https://evil.example.com/",
            {"username": "loginuser", "password": "Test-password-123"},
        )
        self.assertRedirects(response, reverse("dashboard"), target_status_code=302)

    def test_login_follows_next_url_on_this_site(self):
        target = reverse("application_list")
        response = self.client.post(
            reverse("login") + f"?next={target}",
            {"username": "loginuser", "password": "Test-password-123"},
        )
        self.assertRedirects(response, target)
    def test_login_over_https_ignores_plain_http_next_url(self):
        response = self.client.post(
            reverse("login") + "?next=http://testserver/applications/",
            {"username": "loginuser", "password": "Test-password-123"},
            secure=True,
        )
        self.assertRedirects(response, reverse("dashboard"), target_status_code=302)



class ProfileTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="prof", password="Test-password-123", email="prof@example.com"
        )
        CustomUser.objects.create_user(
            username="taken", password="Test-password-123", email="taken@example.com"
        )
        self.client.force_login(self.user)

    def profile_data(self, **overrides):
        data = {
            "first_name": "Prof",
            "last_name": "Santos",
            "email": "prof@example.com",
            "contact_number": "09171234567",
        }
        data.update(overrides)
        return data

    def test_profile_can_be_saved_with_own_email(self):
        response = self.client.post(reverse("profile"), self.profile_data())
        self.assertRedirects(response, reverse("profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.last_name, "Santos")

    def test_profile_cannot_use_another_users_email(self):
        response = self.client.post(
            reverse("profile"), self.profile_data(email="TAKEN@example.com")
        )
        self.assertIn("email", response.context["form"].errors)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "prof@example.com")


class SeedDemoTests(TestCase):
    def test_seed_demo_creates_one_account_per_role_and_can_run_twice(self):
        from io import StringIO

        from django.core.management import call_command

        from applications.models import GuaranteeApplication

        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())

        self.assertEqual(CustomUser.objects.get(username="admin").role, CustomUser.Role.ADMIN)
        patient = CustomUser.objects.get(username="user")
        self.assertEqual(patient.role, CustomUser.Role.PATIENT)
        self.assertTrue(patient.check_password("yousir@2026"))
        self.assertEqual(GuaranteeApplication.objects.filter(user=patient).count(), 3)

    def test_seed_demo_fixes_role_of_existing_admin_account(self):
        from io import StringIO

        from django.core.management import call_command

        old = CustomUser.objects.create_user(
            username="admin", password="kept-password", email="admin@gmail.com"
        )
        call_command("seed_demo", stdout=StringIO())
        old.refresh_from_db()
        self.assertEqual(old.role, CustomUser.Role.ADMIN)
        self.assertTrue(old.check_password("kept-password"))
