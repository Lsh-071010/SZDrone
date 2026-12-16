import hashlib
import itertools
import unittest
from unittest.mock import Mock

import cv2
import numpy as np

from app import ASSETS
from assets import MODELS, SHA256, WEIGHT
from detector import Detector, decode, starts, suppress, tensor
from evaluate import annotations, match


class CoreTests(unittest.TestCase):
    def test_coverage(self):
        for length in (190, 640, 641, 1024, 1920, 4096):
            grid = starts(length, 640, 0.2)
            self.assertEqual(grid[0], 0)
            self.assertEqual(grid[-1], max(0, length - 640))
            self.assertTrue(all(0 < b - a <= 512 for a, b in itertools.pairwise(grid)))

    def test_letterbox_and_offset(self):
        blob, tf = tensor(np.zeros((320, 640, 3), np.uint8))
        self.assertEqual(blob.shape, (1, 3, 640, 640))
        raw = np.zeros((14, 2), np.float32)
        raw[:4, 0] = [0.5, 0.5, 0.25, 0.125]
        raw[7, 0] = 0.85
        out = decode(raw, tf, 640, 320, 50, 100, 1200, 800, 0.25, MODELS["yolov8n"])
        np.testing.assert_allclose(out, [[290, 220, 450, 300, 0.85, 3]], atol=0.0001)

    def test_pixel_coordinates_and_model_mismatch(self):
        _, tf = tensor(np.zeros((320, 640, 3), np.uint8))
        raw = np.zeros((8, 2), np.float32)
        raw[:4, 0] = [320, 320, 160, 80]
        raw[5, 0] = 0.85
        args = (raw, tf, 640, 320, 50, 100, 1200, 800, 0.25)
        out = decode(*args, MODELS["yolo26s"])
        np.testing.assert_allclose(out, [[290, 220, 450, 300, 0.85, 1]], atol=0.0001)
        with self.assertRaises(ValueError):
            decode(*args, MODELS["yolov8n"])

    def test_visdrone_mapping(self):
        path = Mock()
        path.read_text.return_value = "\n".join(
            f"0,0,10,20,1,{cls}" for cls in (9, 4, 10, 6, 1, 0)
        )
        gt, ignore = annotations(path, MODELS["yolo26s"])
        self.assertEqual(gt[:, 4].tolist(), [0, 1, 2, 3])
        self.assertEqual(len(ignore), 1)
        gt, _ = annotations(path, MODELS["yolov8n"])
        self.assertEqual(gt[:, 4].tolist(), [8, 3, 9, 5, 0])

    @unittest.skipUnless(MODELS["yolo26s"].path.is_file(), "local YOLO26s weights")
    def test_vehicle_inference(self):
        engine = Detector("yolo26s")
        boxes, passes, _ = engine.run(np.zeros((320, 720, 3), np.uint8))
        self.assertEqual(passes, 3)
        self.assertEqual(boxes.shape[1], 6)
        self.assertTrue(np.isfinite(boxes).all())

    def test_class_nms(self):
        boxes = np.array(
            [[0, 0, 12, 12, 0.8, 1], [0, 0, 12, 12, 0.7, 2], [1, 1, 12, 12, 0.6, 1]],
            np.float32,
        )
        self.assertEqual(len(suppress(boxes, 0.5)), 2)
        self.assertEqual(suppress(boxes[:0], 0.5).shape, (0, 6))

    def test_match_unique_and_ignore(self):
        gt = np.array([[0, 0, 10, 10, 1], [12, 0, 50, 40, 2]])
        pred = np.array(
            [[0, 0, 10, 10, 0.9, 1], [0, 0, 10, 10, 0.8, 1], [60, 0, 80, 10, 0.8, 3]]
        )
        self.assertEqual(
            match(pred, gt, np.array([[60, 0, 81, 11, -1]])),
            {"tp": 1, "fp": 1, "fn": 1, "small_tp": 1, "small_gt": 1},
        )

    @unittest.skipUnless(WEIGHT.is_file(), "python assets.py")
    def test_inference_shape(self):
        detector = Detector("yolov8n")
        boxes, passes, _ = detector.run(np.zeros((320, 720, 3), np.uint8))
        self.assertEqual(passes, 3)
        self.assertEqual(boxes.shape[1], 6)
        self.assertTrue(np.isfinite(boxes).all())

    @unittest.skipUnless(
        WEIGHT.is_file() and "/sample/0000291" in ASSETS, "python assets.py --samples"
    )
    def test_real_model(self):
        self.assertEqual(hashlib.sha256(WEIGHT.read_bytes()).hexdigest(), SHA256)
        im = cv2.imdecode(
            np.fromfile(ASSETS["/sample/0000291"][1], np.uint8), cv2.IMREAD_COLOR
        )
        engine = Detector("yolov8n")
        for mode in ("full", "fusion"):
            b, n, sec = engine.run(im, mode=mode)
            self.assertEqual(n, 1 if mode == "full" else 7)
            self.assertGreater(len(b), 5)
            self.assertGreater(sec, 0)
            self.assertTrue(np.isfinite(b).all())
            self.assertTrue(
                (b[:, :2] >= 0).all() and (b[:, 2:4] <= im.shape[1::-1]).all()
            )
            self.assertTrue((b[:, 4] >= 0.25).all() and (b[:, 5] < 10).all())


if __name__ == "__main__":
    unittest.main()
