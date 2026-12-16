# Run SZDrone 2.0 locally

SZDrone is a Chinese-language browser UI for detecting and counting small objects in aerial images and sampled video frames. It supports YOLO26s and YOLOv8n with ONNX Runtime on CPU and can fall back to OpenCV DNN. Input frames are processed on the loopback interface.

## Install

Use 64-bit Python 3.12. On Windows, extract the [source archive](https://github.com/Lsh-071010/SZDrone/archive/refs/heads/main.zip) and run `START.bat`. The first launch creates a local virtual environment and downloads dependencies and, if neither model is present, the public YOLOv8n weights. A local package with an embedded runtime and both models can start offline. On Linux, run the following commands.

```bash
git clone https://github.com/Lsh-071010/SZDrone.git
cd SZDrone
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python assets.py
python app.py
```

The model download is verified with SHA-256. The app can run offline after setup. Optional example images require separate [dataset terms](../THIRD_PARTY.md).

## Switch models

Use **检测参数 → 检测模型**. The app lists verified models only. The four-class vehicle model (bus, car, motorcycle, truck) is fine-tuned from YOLO26s and requires a separately supplied `models/exp-6.onnx`. It is selected by default when present. Run `python assets.py --legacy` to add the ten-class YOLOv8n model at `models/visdrone.onnx`. Restart after installing files.

Save results before switching. Switching keeps the input, clears previous detections and reruns still images. Stop video analysis before switching and start it again manually. CSV and JSON include the model name; use the matching label list for class IDs.

## Inspect results

1. Drop a JPG, PNG, WebP, or browser-decodable MP4 or WebM into the window.
2. Choose **整图检测** for whole-frame inference or **切片融合** to combine the whole image with overlapping tiles. Click **重新检测** after changing options.
3. Zoom with the mouse wheel and drag to pan. Double-click to reset. Hover over a box to inspect its confidence.
4. Export a PNG of the current view or all detections in CSV or JSON. Video statistics count detections per sampled frame. There is no identity tracking across frames.
5. Press Ctrl+C in the terminal to stop the local server.

Code is distributed under [AGPL-3.0](../LICENSE). Check the separate terms for the [model and dataset](../THIRD_PARTY.md).
