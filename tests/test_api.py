from unittest.mock import patch
from django.test import TestCase
from rest_framework.test import APIClient
from api.models import RequestRecord
from api.work import do_work


class ApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_health(self):
        self.assertEqual(self.client.get("/healthz").status_code, 200)

    def test_work_deterministic(self):
        self.assertEqual(
            do_work({"message": "hello"}, 10), do_work({"message": "hello"}, 10)
        )

    def test_sync(self):
        r = self.client.post(
            "/sync", {"input": {"message": "hello"}, "iterations": 10}, format="json"
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(RequestRecord.objects.count(), 1)

    @patch("api.views.submit")
    def test_async(self, submit):
        r = self.client.post(
            "/async",
            {
                "input": {"message": "hello"},
                "iterations": 10,
                "callback_url": "http://127.0.0.1:9000/callback",
            },
            format="json",
        )
        self.assertEqual(r.status_code, 202)
        submit.assert_called_once()
