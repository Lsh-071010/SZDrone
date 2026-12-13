import json
from http.client import HTTPConnection
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

from app import create_server


class LocalServiceTests(TestCase):
    def setUp(self):
        with (
            patch("app.check_file", return_value=True),
            patch("app.Detector") as detector,
        ):
            detector.return_value.backend = "test"
            self.server = create_server()
        worker = Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.02},
            daemon=True,
        )
        worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, headers):
        client = HTTPConnection(self.server.address, timeout=5)
        try:
            client.request(method, path, headers=headers)
            r = client.getresponse()
            return r.status, r.read()
        finally:
            client.close()

    def test_config(self):
        status, data = self.request("GET", "/config", {})
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(data)["labels"]), 10)

    def test_unknown_host_rejected(self):
        self.assertEqual(self.request("GET", "/", {"Host": "example.com"})[0], 403)

    def test_unknown_origin_rejected(self):
        self.assertEqual(
            self.request(
                "POST",
                "/detect",
                {"Origin": "https://example.com", "X-Local-Frame": "1"},
            )[0],
            403,
        )

    def test_empty_image(self):
        self.assertEqual(
            self.request(
                "POST",
                "/detect",
                {"Origin": "http://" + self.server.address, "X-Local-Frame": "1"},
            )[0],
            400,
        )
