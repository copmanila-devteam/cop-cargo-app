import json
from unittest.mock import MagicMock, patch

from django.core import mail
from django.core.mail import EmailMultiAlternatives
from django.test import TestCase, override_settings

from Account.brevo_email import BrevoEmailBackend, BrevoEmailError, build_brevo_payload, send_notification_email
from Account.models import UserType
from cashier.models import Campus

BREVO_TEST_SETTINGS = dict(
    EMAIL_BACKEND='Account.brevo_email.BrevoEmailBackend',
    BREVO_API_KEY='test-key',
    DEFAULT_FROM_EMAIL='CarGO <no-reply@cop-cargo.com>',
)


def fake_brevo_response(status_code=201):
    response = MagicMock()
    response.status = status_code
    response.__enter__.return_value = response
    return response


@override_settings(**BREVO_TEST_SETTINGS)
class BrevoEmailTests(TestCase):
    def test_payload_has_sender_recipient_text_and_html(self):
        email_message = EmailMultiAlternatives('Hi', 'plain', None, ['Ana <ana@example.com>'])
        email_message.attach_alternative('<b>rich</b>', 'text/html')
        payload = build_brevo_payload(email_message)
        self.assertEqual(payload['sender'], {'email': 'no-reply@cop-cargo.com', 'name': 'CarGO'})
        self.assertEqual(payload['to'], [{'email': 'ana@example.com', 'name': 'Ana'}])
        self.assertEqual((payload['textContent'], payload['htmlContent']), ('plain', '<b>rich</b>'))

    @patch('urllib.request.urlopen')
    def test_notification_is_posted_to_brevo_with_api_key(self, mock_urlopen):
        mock_urlopen.return_value = fake_brevo_response()
        self.assertTrue(send_notification_email('Subject', 'Body', ['ana@example.com']))
        api_request = mock_urlopen.call_args[0][0]
        self.assertEqual(api_request.get_header('Api-key'), 'test-key')
        self.assertEqual(json.loads(api_request.data)['subject'], 'Subject')

    @override_settings(BREVO_API_KEY='')
    def test_missing_api_key_raises_clear_error(self):
        with self.assertRaises(BrevoEmailError):
            BrevoEmailBackend().send_messages([EmailMultiAlternatives('s', 'b', None, ['a@example.com'])])

    @override_settings(BREVO_API_KEY='')
    def test_notification_helper_returns_false_instead_of_crashing(self):
        self.assertFalse(send_notification_email('s', 'b', ['a@example.com']))


@override_settings(**BREVO_TEST_SETTINGS)
class PasswordResetThroughBrevoTests(TestCase):
    def setUp(self):
        campus, _ = Campus.objects.get_or_create(pk=1, defaults={'name': 'Main'})
        self.user = UserType.objects.create_user(email='leader@example.com', password='OldPassw0rd!', campus=campus)

    @patch('urllib.request.urlopen')
    def test_password_reset_sends_link_email_via_brevo(self, mock_urlopen):
        mock_urlopen.return_value = fake_brevo_response()
        response = self.client.post('/password-reset/', {'email': 'leader@example.com'})
        self.assertRedirects(response, '/password-reset/done/')
        payload = json.loads(mock_urlopen.call_args[0][0].data)
        self.assertEqual(payload['to'], [{'email': 'leader@example.com'}])
        self.assertEqual(payload['subject'], 'CarGO password reset')
        self.assertIn('/reset/', payload['textContent'])
        self.assertIn('/reset/', payload['htmlContent'])

    @patch('urllib.request.urlopen')
    def test_unknown_email_sends_nothing(self, mock_urlopen):
        self.client.post('/password-reset/', {'email': 'nobody@example.com'})
        mock_urlopen.assert_not_called()


@override_settings(**BREVO_TEST_SETTINGS)
class LeaderAccountEmailTests(TestCase):
    def setUp(self):
        self.campus, _ = Campus.objects.get_or_create(pk=1, defaults={'name': 'Main'})

    @patch('urllib.request.urlopen')
    def test_self_registration_sends_welcome_email(self, mock_urlopen):
        mock_urlopen.return_value = fake_brevo_response()
        response = self.client.post(
            '/register/',
            data=json.dumps({'go_group_id': 12345, 'email': 'new.leader@example.com', 'first_name': 'ana',
                             'last_name': 'cruz', 'campus': self.campus.pk, 'password1': 'Str0ng!Pass-word', 'password2': 'Str0ng!Pass-word'}),
            content_type='application/json',
            HTTP_X_REQUESTED_WITH='XMLHttpRequest',
        )
        self.assertEqual(response.json()['status'], 'success')
        payload = json.loads(mock_urlopen.call_args[0][0].data)
        self.assertEqual(payload['subject'], 'Welcome to CarGO')
        self.assertEqual(payload['to'], [{'email': 'new.leader@example.com'}])
        self.assertIn('/login/', payload['textContent'])

    @patch('urllib.request.urlopen')
    def test_password_setup_link_points_to_reset_confirm_and_is_valid(self, mock_urlopen):
        from django.contrib.auth.tokens import default_token_generator
        from Account.account_emails import build_password_setup_link, send_password_setup_email
        mock_urlopen.return_value = fake_brevo_response()
        user = UserType.objects.create_user(email='admin.made@example.com', password=None, campus=self.campus)
        self.assertTrue(send_password_setup_email(user, 'https://cargo.example.com/'))
        payload = json.loads(mock_urlopen.call_args[0][0].data)
        self.assertEqual(payload['subject'], 'Set up your CarGO password')
        link = build_password_setup_link(user, 'https://cargo.example.com/')
        self.assertIn(link, payload['textContent'])
        self.assertTrue(link.startswith('https://cargo.example.com/reset/'))
        token = link.rstrip('/').split('/')[-1]
        self.assertTrue(default_token_generator.check_token(user, token))

    @patch('urllib.request.urlopen')
    def test_password_reset_link_can_set_new_password(self, mock_urlopen):
        from django.contrib.auth.tokens import default_token_generator
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode
        user = UserType.objects.create_user(email='reset.me@example.com', password='OldPassw0rd!', campus=self.campus)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        confirm_url = f'/reset/{uid}/{token}/'
        self.client.get(confirm_url)  # Django redirects to a session-stored set-password URL
        response = self.client.post(
            self.client.get(confirm_url, follow=True).redirect_chain[-1][0],
            {'new_password1': 'N3w!Secure-Pass', 'new_password2': 'N3w!Secure-Pass'},
        )
        user.refresh_from_db()
        self.assertTrue(user.check_password('N3w!Secure-Pass'))
        self.assertEqual(response.status_code, 302)
