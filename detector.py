"""航拍检测核心。按模型分别解析像素或归一化 xywh，统一在原图坐标中去重。"""

import math
import os
import time

from assets import MODELS, check_file

os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(32_000_000))
import cv2
import numpy as np

try:
    if os.getenv("SZDRONE_OPENCV") == "1":
        raise ImportError("OpenCV mode requested")
    import onnxruntime as ort
except (ImportError, OSError, RuntimeError) as e:
    print("Using OpenCV DNN instead of ONNX Runtime:", e, flush=True)
    ort = None

SIDE = 640
SMALL = 32**2
cv2.setNumThreads(1)


def starts(length, tile, overlap):
    """两端覆盖边界，中间均匀分配，避免末尾两片几乎完全重叠。"""
    if length <= tile:
        return [0]
    gaps = math.ceil((length - tile) / (tile * (1 - overlap)))
    return [round(i * (length - tile) / gaps) for i in range(gaps + 1)]


def tensor(im):
    """等比例缩放并填灰边，同时保留反变换参数。"""
    h, w = im.shape[:2]
    r = SIDE / max(w, h)
    nw, nh = max(1, round(w * r)), max(1, round(h * r))
    left, top = (SIDE - nw) // 2, (SIDE - nh) // 2
    pad = np.full((SIDE, SIDE, 3), 114, np.uint8)
    pad[top : top + nh, left : left + nw] = cv2.resize(im, (nw, nh))
    return cv2.dnn.blobFromImage(pad, 1 / 255, swapRB=True), (left, top, nw / w, nh / h)


def decode(output, transform, w, h, x, y, width, height, conf, spec):
    """将候选框还原到原图像素坐标；兼容两种原始检测头。"""
    if output.ndim != 2 or output.shape[0] != 4 + len(spec.labels):
        raise ValueError(f"{spec.title} 输出形状不符：{output.shape}")
    left, top, sx, sy = transform
    scores = output[4:].max(axis=0)
    keep = scores >= conf
    if not keep.any():
        return np.empty((0, 6), np.float32)
    cx, cy, bw, bh = output[:4, keep] * (SIDE if spec.normalized else 1)
    cx, cy = (cx - left) / sx, (cy - top) / sy
    bw, bh = bw / sx, bh / sy
    l, t, r, b = cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2
    valid = (cx >= 0) & (cy >= 0) & (cx < w) & (cy < h)
    # 内部切边处的残框常产生重复计数。交给相邻切片或整图分支处理。
    if x > 0:
        valid &= l > 2
    if y > 0:
        valid &= t > 2
    if x + w < width:
        valid &= r < w - 2
    if y + h < height:
        valid &= b < h - 2
    boxes = np.stack(
        [
            np.clip(l, 0, w) + x,
            np.clip(t, 0, h) + y,
            np.clip(r, 0, w) + x,
            np.clip(b, 0, h) + y,
            scores[keep],
            output[4:, keep].argmax(0),
        ],
        axis=1,
    )
    return boxes[
        valid & ((boxes[:, 2] - boxes[:, 0]) >= 1) & ((boxes[:, 3] - boxes[:, 1]) >= 1)
    ].astype(np.float32)


def suppress(boxes, iou):
    """跨切片、同类别做 NMS。每行是 x1,y1,x2,y2,置信度,类别。"""
    kept = []
    for c in np.unique(boxes[:, 5]):
        group = boxes[boxes[:, 5] == c]
        xywh = group[:, :4].copy()
        xywh[:, 2:] -= xywh[:, :2]
        indices = cv2.dnn.NMSBoxes(xywh.tolist(), group[:, 4].tolist(), 0.0, iou)
        kept.extend(group[i] for i in np.asarray(indices).reshape(-1))
    return np.asarray(sorted(kept, key=lambda row: -row[4]), np.float32).reshape(-1, 6)


class Detector:
    def __init__(self, model_id):
        self.model_id = model_id
        self.spec = spec = MODELS[model_id]
        if not check_file(spec.path, spec.digest):
            raise ValueError(
                f"{spec.title} 权重缺失或校验失败，请检查 {spec.path.name}"
            )
        if ort is not None:
            try:
                opt = ort.SessionOptions()
                opt.intra_op_num_threads = min(4, os.cpu_count() or 1)
                opt.add_session_config_entry("session.intra_op.allow_spinning", "0")
                self.net = ort.InferenceSession(
                    str(spec.path), opt, providers=["CPUExecutionProvider"]
                )
                self.input = self.net.get_inputs()[0].name
                self.backend = "ONNX Runtime " + ort.__version__
                return
            except Exception as err:  # noqa: BLE001 - handle backend-specific initialization errors
                print("ONNX Runtime unavailable:", err, flush=True)
        self.backend = "OpenCV DNN " + cv2.__version__
        self.input = None
        self.net = cv2.dnn.readNetFromONNX(
            np.frombuffer(spec.path.read_bytes(), np.uint8)
        )

    def run(
        self,
        image,
        mode="fusion",
        conf=0.25,
        iou=0.50,
        tile=640,
        overlap=0.20,
        enhance=False,
    ):
        start = time.perf_counter()
        height, width = image.shape[:2]
        if (
            mode not in ("full", "fusion")
            or not 0.05 <= conf <= 0.95
            or not 0.1 <= iou <= 0.9
            or not 320 <= tile <= 1536
            or not 0 <= overlap <= 0.5
        ):
            raise ValueError("参数超出可选范围")
        if enhance:
            # 仅处理亮度通道，减少局部对比度增强引起的偏色。
            lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
            lab[:, :, 0] = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(
                lab[:, :, 0]
            )
            image = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        windows = [(0, 0, width, height)]
        if mode == "fusion" and max(width, height) > tile:
            xs, ys = starts(width, tile, overlap), starts(height, tile, overlap)
            if len(xs) * len(ys) > 100:
                raise ValueError("切片数超过 100，请增大切片边长或减小重叠率")
            windows.extend(
                (x, y, min(tile, width), min(tile, height)) for y in ys for x in xs
            )
        predictions = []
        for x, y, w, h in windows:
            blob, tf = tensor(image[y : y + h, x : x + w])
            if self.input is None:
                self.net.setInput(blob)
                raw = self.net.forward()[0]
            else:
                raw = self.net.run(None, {self.input: blob})[0][0]
            if raw.shape != (4 + len(self.spec.labels), 8400):
                raise ValueError(f"{self.spec.title} 输出形状不符：{raw.shape}")
            predictions.append(
                decode(raw, tf, w, h, x, y, width, height, conf, self.spec)
            )
        boxes = suppress(np.concatenate(predictions), iou)
        return boxes, len(windows), time.perf_counter() - start
