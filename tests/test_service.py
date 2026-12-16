import json
from http.client import HTTPConnection
from threading import Thread
from unittest import TestCase
from unittest.mock import Mock, patch

import cv2
import numpy as np

from app import create_server
from assets import MODELS


class LocalServiceTests(TestCase):
    def setUp(self):
        def engine(key):
            obj = Mock(model_id=key, backend="test")
            obj.run.return_value = (np.empty((0, 6)), 1, 0.01)
            return obj

        self.detector = self.enterContext(patch("app.Detector", side_effect=engine))
        with patch("app.available_models", return_value=MODELS):
            self.server = create_server()
        worker = Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.02},
            daemon=True,
        )
        worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, headers, body=None):
        client = HTTPConnection(self.server.address, timeout=5)
        try:
            client.request(method, path, headers=headers, body=body)
            r = client.getresponse()
            return r.status, r.read()
        finally:
            client.close()

    def test_config(self):
        status, data = self.request("GET", "/config", {})
        self.assertEqual(status, 200)
        config = json.loads(data)
        self.assertEqual(config["defaultModel"], "yolo26s")
        self.assertEqual(len(config["labels"]), 4)
        self.assertEqual(len(config["models"]["yolov8n"]["labels"]), 10)

    def test_only_legacy_installed(self):
        with (
            patch("app.available_models", return_value={"yolov8n": MODELS["yolov8n"]}),
            create_server() as server,
        ):
            self.assertEqual(server.default_model, "yolov8n")

    def test_switch_and_reject_unknown_model(self):
        url = "/detect?mode=full&conf=0.25&iou=0.5&tile=640&overlap=0.2&enhance=0"
        headers = {"Origin": "http://" + self.server.address, "X-Local-Frame": "1"}
        image = cv2.imencode(".png", np.zeros((16, 16, 3), np.uint8))[1].tobytes()
        for model in ("yolo26s", "yolov8n", "yolov8n", "yolo26s"):
            status, data = self.request("POST", url + "&model=" + model, headers, image)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(data)["model"], model)
            self.assertEqual(self.server.engine.model_id, model)
        self.assertEqual(
            self.request("POST", url + "&model=other", headers, image)[0], 400
        )
        self.assertEqual(self.detector.call_count, 3)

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
