"""Release 1.24.67: the security headers a site scan asks for."""
from django.conf import settings
from django.test import TestCase, override_settings


class SecurityHeaderTests(TestCase):
    def test_every_answer_carries_both_headers(self):
        for path in ("/login/", "/service-worker.js", "/does-not-exist/"):
            response = self.client.get(path)
            self.assertIn("default-src 'self'", response["Content-Security-Policy"], path)
            self.assertIn("frame-ancestors 'self'", response["Content-Security-Policy"], path)
            self.assertIn("camera=()", response["Permissions-Policy"], path)

    @override_settings(SECURE_HSTS_SECONDS=604800, SECURE_SSL_REDIRECT=False)
    def test_https_answers_carry_strict_transport_security(self):
        response = self.client.get("/login/", secure=True)
        self.assertIn("max-age=604800", response["Strict-Transport-Security"])
