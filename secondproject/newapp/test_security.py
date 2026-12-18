import os
import runpy
from pathlib import Path
from unittest.mock import patch

from django.test import Client, TestCase, override_settings


def profile(**env):
    # Load the real settings for each profile without changing process-wide Django config.
    with patch.dict(os.environ, dict(DJANGO_SECRET_KEY='temporary-test-key', **env), clear=True):
        settings = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'secondproject' / 'settings.py'))
    return override_settings(**{
        key: value for key, value in settings.items()
        if key.startswith('SECURE_') or key in (
            'DEBUG', 'SESSION_COOKIE_SECURE', 'CSRF_COOKIE_SECURE', 'X_FRAME_OPTIONS'
        )
    })


class TransportTests(TestCase):
    @profile()
    def test_http_redirect_preserves_query_and_ignores_untrusted_header(self):
        response = self.client.get('/kitchen/?page=2', HTTP_X_FORWARDED_PROTO='https')
        self.assertRedirects(response, 'https://testserver/kitchen/?page=2',
                             status_code=301, fetch_redirect_response=False)
        self.assertNotIn('Strict-Transport-Security', response)

    @profile()
    def test_https_response_headers(self):
        response = self.client.get('/reservation/', secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Strict-Transport-Security'], 'max-age=300')
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(response['X-Frame-Options'], 'DENY')

    def check_cookies(self, secure):
        browser = Client()
        response = browser.get('/reservation/', secure=secure)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(bool(response.cookies['csrftoken']['secure']), secure)
        response = browser.get('/cart/', secure=secure)
        self.assertEqual(bool(response.cookies['sessionid']['secure']), secure)
        self.assertTrue(response.cookies['sessionid']['httponly'])

    @profile()
    def test_secure_cookies(self):
        self.check_cookies(True)

    @profile(DJANGO_DEBUG='1')
    def test_local_http(self):
        self.check_cookies(False)
        self.assertNotIn('Strict-Transport-Security', self.client.get('/', secure=True))

    @profile(DJANGO_SSL_REDIRECT='0', DJANGO_HSTS_SECONDS='0')
    def test_platform_redirect_and_staged_hsts(self):
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertNotIn('Strict-Transport-Security', self.client.get('/', secure=True))
        self.check_cookies(True)
