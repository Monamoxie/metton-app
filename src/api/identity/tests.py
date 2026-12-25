import os
from unittest.mock import patch

from django.core import mail
from core import settings
from core.services import EmailService
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase

from identity.enums import VerificationTypes
from identity.models.user import User
from identity.services.verification_token_service import VerificationTokenService

NEW_PASSWORD = "a-Much-Longer-Pass-9"


class PasswordChangedEmailTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="ann@example.com", password="old-Password-123")

    def sent(self, delay):
        """The (subject, recipients, template, context) of each email queued."""
        return [call.args for call in delay.call_args_list]

    @patch("dashboard.tasks.email_sender.delay")
    def test_updating_the_password_emails_the_owner(self, delay):
        self.client.force_authenticate(self.user)
        response = self.client.patch(
            "/api/v1/identity/password-update",
            {
                "current_password": "old-Password-123",
                "new_password": NEW_PASSWORD,
                "confirm_new_password": NEW_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        [(subject, recipients, template, context)] = self.sent(delay)
        self.assertEqual(recipients, ["ann@example.com"])
        self.assertIn("password_updated.email.html", template)
        self.assertTrue(context["reset_link"].endswith("/identity/forgot-password"))

    @patch("dashboard.tasks.email_sender.delay")
    def test_a_failed_update_sends_nothing(self, delay):
        self.client.force_authenticate(self.user)
        response = self.client.patch(
            "/api/v1/identity/password-update",
            {
                "current_password": "wrong-password",
                "new_password": NEW_PASSWORD,
                "confirm_new_password": NEW_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)
        delay.assert_not_called()

    @patch("dashboard.tasks.email_sender.delay")
    def test_resetting_a_forgotten_password_emails_the_owner(self, delay):
        token = VerificationTokenService(VerificationTypes.FORGOT_PASSWORD_VERIFICATION.value).generate_token(
            self.user
        )
        response = self.client.patch(
            "/api/v1/identity/password-reset",
            {"token": token, "password": NEW_PASSWORD, "password_confirmation": NEW_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        [(subject, recipients, template, context)] = self.sent(delay)
        self.assertEqual(recipients, ["ann@example.com"])

    @patch("dashboard.tasks.email_sender.delay", side_effect=ConnectionError("broker down"))
    def test_a_down_mail_queue_does_not_undo_the_password_change(self, delay):
        self.client.force_authenticate(self.user)
        response = self.client.patch(
            "/api/v1/identity/password-update",
            {
                "current_password": "old-Password-123",
                "new_password": NEW_PASSWORD,
                "confirm_new_password": NEW_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))


class PasswordChangedEmailContentTests(TestCase):
    def test_the_email_says_what_happened_and_links_to_a_reset(self):
        template = os.path.join(
            settings.BASE_DIR, "identity/templates/identity/emails/password_updated.email.html"
        )
        EmailService.push(
            subject="Your Metton password was changed",
            recipients="ann@example.com",
            template=template,
            context={"reset_link": "http://localhost:4000/identity/forgot-password"},
        )
        [message] = mail.outbox
        html = message.alternatives[0][0]
        self.assertIn("Your Metton password has just been changed", html)
        self.assertIn('href="http://localhost:4000/identity/forgot-password"', html)
