# SZDrone · 深巡
## 轻量级无人机航拍微小目标检测与智能统计系统(Lightweight UAV Aerial Object Detection & Analytics)

SZDrone 是一款面向低空巡检与无人机航拍场景的开源微小目标检测与智能统计系统，致力于解决高分辨率航拍影像中目标尺度小、分布密集及复杂背景干扰等问题。

项目基于 YOLOv8n 目标检测模型，结合 ONNX Runtime 推理引擎，采用重叠切片推理、整图与局部检测结果融合、非极大值抑制（NMS）及局部对比度增强等技术，提高复杂航拍场景下微小目标的检出能力。

系统提供直观的 Web 可视化交互界面，集成图像检测、视频采样分析、多类别目标统计、空间密度热力图及结构化数据导出等功能。支持纯 CPU 运行与本地离线部署，无需独立显卡。

在 VisDrone2019-DET 验证集的 100 张图像对照测试中，切片融合策略将微小目标召回率从 31.84% 提升至 53.39%，提升了 21.55 个百分点，同时也增加了推理耗时与误检数量。

项目可用于低空巡检、城市交通观察、车辆分布统计及无人机视觉算法研究等场景。

**在本机分析无人机航拍照片与视频，找出远处的小目标，按类别统计并导出结果。**

Local aerial object detection with tiled YOLOv8n inference, video sampling and per-frame counts. Runs on CPU with a browser UI. [English quick start](docs/quickstart-en.md)

[![Python 3.12](https://img.shields.io/badge/Python-3.12-245681)](https://www.python.org/downloads/)
[![License: AGPL-3.0](https://img.shields.io/badge/License-AGPL--3.0-00796B)](LICENSE)
[使用说明](#使用方法) · [评测与复现](docs/benchmarks.md) · [参与贡献](CONTRIBUTING.md)

当一幅宽 1,920 像素的照片缩到 640 像素时，原本宽 12 像素的行人只剩约 4 像素。SZDrone 可以把原图分成重叠区域，分别检测后再合并到原图。你可以在同一张照片上切换两种方式，查看新增的框并人工复核。

| 任务 | 建议操作 |
| --- | --- |
| 快速浏览 | 使用整图检测，按类别筛选行人、车辆等 10 类目标 |
| 检查远处细节 | 选择切片融合，放大或拖动画面，悬停查看置信度 |
| 观察目标分布 | 切换原图、检测框、相对密度热图，按需开启局部对比度增强 |
| 视频抽查 | 选择采样间隔，查看已分析帧的峰值与均值，结束后回看 |
| 保存结果 | 导出标注图 PNG、逐框 CSV、含推理参数的 JSON |

## 快速开始

推荐使用 **64 位 Python 3.12** 和 Edge 或 Chrome。无需 CUDA 或独立显卡。首次安装需要从 PyPI 获取依赖并从 Hugging Face 下载约 12 MB 的 [EdgeFirst YOLOv8n 航拍模型](https://huggingface.co/EdgeFirst/visdrone-yolov8-det)。下载脚本会校验 SHA-256。安装完成后可断网运行。

### Windows

1. [下载源码 ZIP](https://github.com/Lsh-071010/SZDrone/archive/refs/heads/main.zip)，右键选择“全部解压”。
2. 如果尚未安装 Python，请安装 [Python 3.12 x64](https://www.python.org/downloads/release/python-31210/)，勾选加入 PATH，保留 pip 和 venv。
3. 双击 `START.bat`。脚本会在项目目录创建虚拟环境、准备模型并打开浏览器。后续启动仍双击同一文件。
4. 拖入一张本地航拍图。使用期间请保留命令行窗口，结束时在窗口中按 Ctrl+C。

### Linux 或 macOS

在支持依赖包的 Python 3.12 环境中执行以下命令。

```bash
git clone https://github.com/Lsh-071010/SZDrone.git
cd SZDrone
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python assets.py
python app.py
```

如需手动指定端口，可运行 `python app.py --no-browser --port 8765`，再访问终端显示的地址。程序只监听本机回环地址。图像由浏览器解码后提交给本机服务，服务端不保存输入图像。

## 使用方法

- **图片**支持 JPG、PNG 和 WebP。单帧上限为 3,200 万像素，最长边不超过 16,000 像素。默认切片边长 640、目标重叠率 20%、置信度下限 0.25、同类 NMS 阈值 0.50。调整参数后点击“重新检测”。
- **视频**支持浏览器可解码的 MP4 和 WebM，每次最多采样 600 帧。程序按帧计数，未进行跨帧跟踪，因此不能把逐帧数量累加为独立人数或车流量。
- **统计**按去重后的框计数。微小目标指原图框面积小于 1,024 平方像素的目标。类别筛选影响 PNG 和屏幕显示，CSV、JSON 仍保留全部类别。
- **可选样例**仅供符合 [VisDrone 数据使用条款](https://aiskyeye.com/data-protection/) 的学术用途。在已激活的环境中运行 `python assets.py --samples`，下载验证集归档并提取 5 张样图及标注。重启后可从界面选取。使用自己的图片无需下载数据集。Windows 也可在项目目录中运行 `.\.venv\Scripts\python.exe assets.py --samples`。

## 检测效果

在同一批 100 张 VisDrone2019-DET 验证图上的 CPU 对照结果如下，置信度为 0.25。

| 推理方式 | 精确率 | 召回率 | 微小目标召回率 | F1 | 图/秒 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 整图 | 70.81% | 44.80% | 31.84% | 54.88% | 4.90 |
| 整图与切片融合 | 58.57% | 61.92% | 53.39% | 60.20% | 0.78 |

切片融合多匹配了 1,065 个微小目标，同时增加了 1,818 个误检。优先快速浏览时建议使用整图模式，需要检查远处细节时再切换切片。速度与硬件有关。详见[实验设置、指标定义与复现方法](docs/benchmarks.md)。

## 常见问题

**模型下载中断或网络受限**

可从[固定版本的原始文件](https://huggingface.co/EdgeFirst/visdrone-yolov8-det/resolve/fe0657ddd8a2f678e5596e15efb9189aac198d1b/640/onnx/visdrone-yolov8n-det-fp32-640.onnx)手动下载，创建 `models` 文件夹，将下载文件命名为 `models/visdrone.onnx`。运行 `python assets.py` 校验。若已有文件校验失败，请先将它移出目录。其他 ONNX 模型可能采用不同输出格式。

**无法加载推理后端**

程序优先使用 ONNX Runtime，加载失败时尝试 OpenCV DNN。Windows 出现 DLL 错误时，可安装或修复 [Microsoft Visual C++ x64 运行库](https://aka.ms/vs/17/release/vc_redist.x64.exe)。Windows N 版本还可能需要 Media Feature Pack。

**切片过多或速度较慢**

单张图最多允许 100 个局部窗口。增大切片边长或减小重叠率，视频可增大采样间隔。

## 代码与许可

源码按 [GNU AGPL-3.0](LICENSE) 发布。模型、数据集和其他依赖保留各自的授权条款，详见[第三方资源说明](THIRD_PARTY.md)。仓库不含权重、样图、用户素材或 Python 运行环境。请仅处理有权使用的素材，并人工复核检测结果。
