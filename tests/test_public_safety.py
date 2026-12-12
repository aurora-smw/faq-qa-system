import unittest
from unittest import mock

import web_demo


def _request(headers=None, client=("1.2.3.4", 1234)):
    from starlette.requests import Request

    raw = [(key.lower().encode(), value.encode()) for key, value in (headers or {}).items()]
    return Request({"type": "http", "headers": raw, "client": client})


class HealthTest(unittest.TestCase):
    def test_health_payload_reports_ok(self):
        payload = web_demo._health_payload()
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["faq_count"], web_demo.FAQ_COUNT)
        self.assertEqual(payload["version"], web_demo.APP_VERSION)
        self.assertGreaterEqual(payload["uptime_s"], 0)
        self.assertIn("admin_auth", payload)
        self.assertIn("rate_limit_per_min", payload)

    def test_gzip_middleware_is_registered(self):
        names = [middleware.cls.__name__ for middleware in web_demo.app.user_middleware]
        self.assertIn("GZipMiddleware", names)


class AdminAuthTest(unittest.TestCase):
    def test_open_when_token_unset(self):
        with mock.patch.object(web_demo, "ADMIN_TOKEN", ""):
            self.assertTrue(web_demo._check_admin(_request()))

    def test_token_required_when_configured(self):
        with mock.patch.object(web_demo, "ADMIN_TOKEN", "s3cret"):
            self.assertFalse(web_demo._check_admin(_request()))
            self.assertFalse(web_demo._check_admin(_request({"x-admin-token": "wrong"})))
            self.assertTrue(web_demo._check_admin(_request({"x-admin-token": "s3cret"})))


class RateLimitTest(unittest.TestCase):
    def setUp(self):
        self._old_limit = web_demo.RATE_LIMIT_PER_MIN
        web_demo.RATE_LIMIT_PER_MIN = 3
        web_demo._RATE_HITS.clear()
        self.addCleanup(self._restore)

    def _restore(self):
        web_demo.RATE_LIMIT_PER_MIN = self._old_limit
        web_demo._RATE_HITS.clear()

    def test_limits_per_ip(self):
        for _ in range(3):
            self.assertFalse(web_demo._rate_limited(_request()))
        self.assertTrue(web_demo._rate_limited(_request()))
        self.assertFalse(web_demo._rate_limited(_request(client=("8.8.8.8", 1))))

    def test_forwarded_for_uses_first_ip(self):
        headers = {"x-forwarded-for": "203.0.113.7, 10.0.0.1"}
        for _ in range(3):
            self.assertFalse(web_demo._rate_limited(_request(headers)))
        self.assertTrue(web_demo._rate_limited(_request(headers)))

    def test_api_ask_returns_429_when_exceeded(self):
        first = web_demo.api_ask(_request(), question="图书馆几点开门？")
        self.assertEqual(first.status_code, 200)
        web_demo.api_ask(_request(), question="图书馆几点开门？")
        web_demo.api_ask(_request(), question="图书馆几点开门？")
        blocked = web_demo.api_ask(_request(), question="图书馆几点开门？")
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("Retry-After", blocked.headers)
