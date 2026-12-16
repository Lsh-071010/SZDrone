# 第三方资源与署名

仓库中的 Python、HTML、CSS、JavaScript、测试与项目文档按 [GNU AGPL-3.0](LICENSE) 发布。下载的模型、验证集和软件依赖保留各自的授权与使用条件。

## 推理模型

- YOLO26s 车辆模型：基于 [Ultralytics YOLO26s](https://github.com/ultralytics/ultralytics) 训练的四类检测模型，由使用者在本机提供。公开仓库不分发该权重或训练数据。使用时请遵守上游模型和训练数据的授权条件。
- [EdgeFirst Model Zoo / Au-Zone Technologies](https://huggingface.co/EdgeFirst/visdrone-yolov8-det) 发布的 VisDrone YOLOv8n，640 × 640，ONNX FP32。使用的版本与 SHA-256 固定在 [assets.py](assets.py)。
- 上游项目为 [Ultralytics YOLO](https://github.com/ultralytics/ultralytics)。根据上述 EdgeFirst 模型发布页的声明，权重 © Ultralytics Inc.，采用 AGPL-3.0。模型卡、发布方评测与元数据由 Au-Zone Technologies 按 CC BY-NC 4.0 提供。
- 本项目未将原始权重文件纳入 Git 历史，下载前请阅读发布方条款。README 的对照指标由本项目评测程序测得。

## 可选数据

[VisDrone2019-DET](https://github.com/VisDrone/VisDrone-Dataset) 来自天津大学 AISKYEYE 团队。[发布方的数据使用说明](https://aiskyeye.com/data-protection/) 限定学术用途，并列出 CC BY-NC-SA 3.0 条款。请遵守署名、非商业及相同方式共享等条件。数据的授权独立于源码。

默认启动只需模型与自己的输入文件。显式选择 `--samples` 时，脚本从 [Ultralytics assets 镜像](https://github.com/ultralytics/assets/releases/download/v0.0.0/VisDrone2019-DET-val.zip) 下载验证集归档，核验摘要并只保留 5 个样例及标注。请勿将本地数据、含隐私的拍摄素材或未经授权的输出提交至仓库。

## 依赖与技术参考

- [NumPy](https://github.com/numpy/numpy)、[OpenCV Python](https://github.com/opencv/opencv-python)、[ONNX Runtime](https://github.com/microsoft/onnxruntime)。安装版本见 requirements.txt，授权与相关声明见各自发布包。
- Zhu et al., [Vision Meets Drones: A Challenge](https://arxiv.org/abs/1804.07437), 2018.
- Akyon et al., [Slicing Aided Hyper Inference and Fine-tuning for Small Object Detection](https://arxiv.org/abs/2202.06934), 2022. 项目自行实现窗口生成、坐标还原与融合，不依赖 SAHI 软件包。
