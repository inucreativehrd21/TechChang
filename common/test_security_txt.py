from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse


class SecurityTxtTests(TestCase):
    def setUp(self):
        self.url = reverse('security_txt')

    @override_settings(SECURITY_CONTACT='')
    def test_unconfigured_endpoint_returns_404(self):
        self.assertEqual(self.url, '/.well-known/security.txt')
        self.assertEqual(self.client.get(self.url, secure=True).status_code, 404)

    @override_settings(SECURITY_CONTACT='mailto:security@example.com')
    def test_plain_text_fields_expire_after_180_days(self):
        now = datetime(2026, 12, 7, 12, 30, tzinfo=timezone.utc)
        try_at = now + timedelta(days=1)
        for requested_at in (now, try_at):
            with self.subTest(requested_at=requested_at), patch(
                'community.views.base_views.timezone.now', return_value=requested_at,
            ):
                response = self.client.get(self.url, secure=True)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Content-Type'], 'text/plain; charset=utf-8')
                expires = requested_at + timedelta(days=180)
                self.assertEqual(response.content.decode().splitlines(), [
                    'Contact: mailto:security@example.com',
                    f'Expires: {expires:%Y-%m-%dT%H:%M:%SZ}',
                    'Preferred-Languages: ko, en',
                ])

    @override_settings(SECURITY_CONTACT='https://example.com/report')
    def test_https_contact_form_is_supported(self):
        response = self.client.get(self.url, secure=True)
        self.assertContains(response, 'Contact: https://example.com/report')

    def test_invalid_and_multiline_contacts_return_404(self):
        for contact in (
            'security@example.com', 'http://example.com/report', 'https://',
            'mailto:security@example.com\nPolicy: https://example.com/fake',
        ):
            with self.subTest(contact=contact), override_settings(SECURITY_CONTACT=contact):
                self.assertEqual(self.client.get(self.url, secure=True).status_code, 404)
