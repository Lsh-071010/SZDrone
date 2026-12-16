"""本机界面与推理 API。只监听回环地址，不保存用户图像。"""

import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from assets import EXAMPLES, ROOT, VERSION, available_models
from detector import SMALL, Detector, cv2, np

SAMPLES = []
ASSETS = {
    "/": ("text/html; charset=utf-8", ROOT / "static/index.html"),
    "/ui.js": ("text/javascript; charset=utf-8", ROOT / "static/ui.js"),
    "/style.css": ("text/css; charset=utf-8", ROOT / "static/style.css"),
}
for stem, name in EXAMPLES.items():
    image = ROOT / "samples" / "images" / f"{stem}.jpg"
    if image.is_file():
        key = stem.split("_")[0]
        ASSETS["/sample/" + key] = ("image/jpeg", image)
        SAMPLES.append((name, key))
gate = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def send(self, data, content="application/json; charset=utf-8", status=200):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
        )
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.headers.get("Host") == self.server.address

    def do_GET(self):
        path = urlsplit(self.path).path
        if not self.allowed():
            return self.send_error(403)
        if path == "/config":
            return self.send(
                {
                    "version": VERSION,
                    "defaultModel": self.server.default_model,
                    "models": {
                        key: {"title": spec.title, "labels": spec.labels}
                        for key, spec in self.server.models.items()
                    },
                    "labels": self.server.models[self.server.default_model].labels,
                    "samples": SAMPLES,
                    "small": SMALL,
                    "backend": self.server.engine.backend,
                }
            )
        if path in ASSETS:
            mime, file = ASSETS[path]
            return self.send(file.read_bytes(), mime)
        self.send_error(404)

    def do_POST(self):
        url = urlsplit(self.path)
        if (
            not self.allowed()
            or url.path != "/detect"
            or self.headers.get("Origin") != "http://" + self.server.address
            or self.headers.get("X-Local-Frame") != "1"
        ):
            return self.send_error(403)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not 0 < length <= 96 * 1024 * 1024:
                raise ValueError("单帧过大或内容为空，请缩小图片")
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            model_id = q.get("model", self.server.default_model)
            if model_id not in self.server.models:
                raise ValueError("所选模型不可用，请核对本地权重并重启服务")
            options = {
                "mode": q["mode"],
                "tile": int(q["tile"]),
                "overlap": float(q["overlap"]),
                "conf": float(q["conf"]),
                "iou": float(q["iou"]),
                "enhance": q["enhance"] == "1",
            }
            buf = self.rfile.read(length)
            with gate:
                image = cv2.imdecode(np.frombuffer(buf, np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    raise ValueError("无法解码图片，请选择 JPG、PNG 或 WebP")
                # Bind the request and its results to the same model even across browser tabs.
                if self.server.engine.model_id != model_id:
                    self.server.engine = Detector(model_id)
                engine = self.server.engine
                boxes, passes, elapsed = engine.run(image, **options)
            self.send(
                {
                    "model": model_id,
                    "backend": engine.backend,
                    "boxes": boxes.tolist(),
                    "passes": passes,
                    "ms": round(elapsed * 1000, 1),
                }
            )
        except (ValueError, KeyError) as err:
            self.send({"error": str(err)}, status=400)
        except cv2.error:
            self.send(
                {"error": "图像解码失败，单帧请控制在 3200 万像素以内。"}, status=400
            )
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:  # noqa: BLE001 - keep backend details in the local log only
            import traceback

            traceback.print_exc()
            self.send({"error": "推理失败，详情见启动窗口。"}, status=500)


def create_server(port=0):
    models = available_models()
    if not models:
        raise RuntimeError(
            "没有通过校验的模型，请运行 python assets.py 并查看 README.md。"
        )
    default_model = next(iter(models))
    engine = Detector(default_model)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.address = "127.0.0.1:" + str(server.server_port)
    server.models = models
    server.default_model = default_model
    server.engine = engine
    return server


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--port", type=int, default=0, help="Use a free local port by default."
    )
    p.add_argument("--no-browser", action="store_true")
    args = p.parse_args()
    with create_server(args.port) as service:
        print(service.engine.backend, flush=True)
        address = "http://" + service.address + "/"
        print(
            f"SZDrone {VERSION} | Open in your browser:",
            address,
            "\nKeep this window open. Press Ctrl+C to exit.",
            flush=True,
        )
        if not args.no_browser:
            threading.Timer(0.5, webbrowser.open, args=(address,)).start()
        try:
            service.serve_forever()
        except KeyboardInterrupt:
            pass
