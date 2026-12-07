from unittest.mock import patch

from django.db import OperationalError
from django.test import TestCase, override_settings
from django.urls import reverse

from community.models import DailyVisitor


@override_settings(SECURE_SSL_REDIRECT=True)
class HealthCheckTests(TestCase):
    def test_https_get_runs_database_check_and_is_exempt_from_rate_limit_and_visitor_tracking(self):
        with patch('common.middleware.SecurityMiddleware.is_rate_limited', return_value=True) as limit:
            response = self.client.get(
                reverse('healthz'),
                secure=True,
                HTTP_ACCEPT='text/html',
                HTTP_USER_AGENT='Mozilla/5.0 Chrome/130',
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b'ok')
        self.assertEqual(response['Content-Type'], 'text/plain')
        self.assertEqual(response['Cache-Control'], 'no-store')
        limit.assert_not_called()
        self.assertFalse(DailyVisitor.objects.exists())

    @patch('common.health.connection')
    def test_database_error_returns_no_details(self, database):
        cursor = database.cursor.return_value.__enter__.return_value
        cursor.execute.side_effect = OperationalError('private hostname and version')
        response = self.client.get('/healthz', secure=True)
        cursor.execute.assert_called_once_with('SELECT 1')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.content, b'unavailable')
        self.assertEqual(response['Content-Type'], 'text/plain')
        self.assertEqual(response['Cache-Control'], 'no-store')

    def test_http_redirects_to_https(self):
        self.assertRedirects(self.client.get('/healthz'), 'https://testserver/healthz',
                             status_code=301, fetch_redirect_response=False)
