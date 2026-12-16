"""VisDrone-DET 对照实验。使用简化的单阈值指标，非官方 AP。"""

import argparse
import csv
import hashlib
import json
import platform
from pathlib import Path

import cv2
import numpy as np

from assets import MODELS, ROOT, available_models
from detector import SMALL, Detector


def annotations(path, spec):
    mapping = {category: i for i, category in enumerate(spec.visdrone_ids)}
    valid, ignore = [], []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        x, y, w, h, score, cls = map(int, line.strip().split(",")[:6])
        if w <= 0 or h <= 0:
            continue
        if score <= 0 or not 1 <= cls <= 10:
            ignore.append([x, y, x + w, y + h, -1])
        elif cls in mapping:
            valid.append([x, y, x + w, y + h, mapping[cls]])
    return tuple(np.asarray(rows, float).reshape(-1, 5) for rows in (valid, ignore))


def area(a):
    return (a[..., 2] - a[..., 0]) * (a[..., 3] - a[..., 1])


def intersection(box, others):
    wh = np.minimum(box[2:4], others[:, 2:4]) - np.maximum(box[:2], others[:, :2])
    return np.maximum(0, wh).prod(axis=1)


def match(pred, gt, ignore):
    used = np.zeros(len(gt), bool)
    small = area(gt) < SMALL
    fp = 0
    for box in sorted(pred, key=lambda r: -r[4]):
        inter = intersection(box, gt)
        iou = inter / (area(gt) + area(box) - inter)
        candidates = np.where((gt[:, 4] == box[5]) & ~used & (iou >= 0.5))[0]
        if len(candidates):
            used[candidates[iou[candidates].argmax()]] = True
        elif not np.any(intersection(box, ignore) >= area(box) * 0.5):
            fp += 1
    return {
        "tp": int(used.sum()),
        "fp": fp,
        "fn": int((~used).sum()),
        "small_tp": int((small & used).sum()),
        "small_gt": int(small.sum()),
    }


def summary(rows):
    s = {
        k: sum(row[k] for row in rows)
        for k in ("tp", "fp", "fn", "small_tp", "small_gt", "seconds")
    }
    t, p, n = s["tp"], s["fp"], s["fn"]

    def ratio(x, y):
        return round(x / y, 5) if y else None

    return dict(
        **s,
        images=len(rows),
        precision=ratio(t, t + p),
        recall=ratio(t, t + n),
        f1=ratio(2 * t, 2 * t + p + n),
        small_recall=ratio(s["small_tp"], s["small_gt"]),
        fps=ratio(len(rows), s["seconds"]),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--data", type=Path, default=ROOT / "samples")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    parser.add_argument(
        "--limit", type=int, default=0, help="按文件名字典序等距取样，0 表示全部"
    )
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--tile", type=int, default=640)
    parser.add_argument("--overlap", type=float, default=0.20)
    parser.add_argument("--iou", type=float, default=0.50)
    parser.add_argument("--enhance", action="store_true")
    args = parser.parse_args()
    files = sorted((args.data / "images").glob("*.jpg"))
    if not files or args.limit < 0:
        parser.error(
            "请指定 --data 目录（包含 images/*.jpg 与 annotations/*.txt）并检查 --limit"
        )
    if 0 < args.limit < len(files):
        files = [
            files[i] for i in np.linspace(0, len(files) - 1, args.limit, dtype=int)
        ]
    models = available_models()
    model_id = args.model or next(iter(models), None)
    if model_id not in models:
        parser.error("模型缺失或校验失败，请运行 python assets.py")
    settings = {
        k: v
        for k, v in vars(args).items()
        if k not in ("data", "out", "limit", "model")
    }
    detector = Detector(model_id)
    info = {
        "settings": settings,
        "python": platform.python_version(),
        "os": platform.system(),
        "runtime": detector.backend,
        "model": model_id,
        "labels": detector.spec.labels,
        "weight_sha256": hashlib.sha256(detector.spec.path.read_bytes()).hexdigest(),
    }
    detector.run(np.zeros((640, 640, 3), np.uint8), mode="full")
    rows = []
    for idx, path in enumerate(files):
        gt, ignore = annotations(
            args.data / "annotations" / path.with_suffix(".txt").name, detector.spec
        )
        im = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            raise ValueError(path)
        for mode in ("full", "fusion"):
            boxes, passes, sec = detector.run(im, mode=mode, **settings)
            rows.append(
                dict(
                    image=path.name,
                    model=model_id,
                    mode=mode,
                    passes=passes,
                    seconds=round(sec, 6),
                    **match(boxes, gt, ignore),
                )
            )
        print(f"{idx + 1}/{len(files)} {path.name}", flush=True)
    for mode in ("full", "fusion"):
        info[mode] = summary([r for r in rows if r["mode"] == mode])
    args.out.mkdir(exist_ok=True, parents=True)
    with (args.out / "details.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    data = json.dumps(info, ensure_ascii=False, indent=2)
    (args.out / "summary.json").write_text(data, encoding="utf-8")
    print(data)


if __name__ == "__main__":
    main()
