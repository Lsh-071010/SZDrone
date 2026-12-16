# 参与 SZDrone

## 代码分布

| 路径 | 作用 |
| --- | --- |
| app.py | 本机 HTTP 服务、参数校验、推理调度 |
| assets.py | 模型注册表、固定下载地址、摘要校验、样例提取 |
| detector.py | 按比例补边、切片、模型推理、坐标还原、同类 NMS |
| static/ | 浏览器端图像与视频解码、标注、交互和导出 |
| evaluate.py | 读取 VisDrone 标注并计算对比指标 |
| tests/ | 几何、合并、评测、下载与本机服务测试 |

## 开发与检查

在 Python 3.12 环境中安装 requirements.txt 后运行以下命令。Node.js 仅用于检查前端语法。

```sh
python -m unittest discover -s tests -v
node --check static/ui.js
```

没有本地权重或样图时，依赖这些资源的测试会按需跳过。其余测试不需要下载模型。使用 `python assets.py --legacy` 可启用旧模型推理测试。YOLO26s 实测需要本机权重，勿上传。若符合数据条款，可用 `python assets.py --samples` 运行完整验证。也可设置环境变量 `SZDRONE_OPENCV=1` 验证备用推理后端。

## 提交改动

1. 从 main 创建分支，尽量让一个提交解决一个明确问题。
2. 变更检测逻辑时补充可复现的测试，比较指标时列明图像集合、后端与参数。
3. 提交前查看 `git diff --cached --stat`。不要提交权重、原始航拍图、口令、用户路径或个人身份信息。
4. 在 Pull Request 中说明改动原因、运行环境、测试结果与可能影响。反馈问题时优先用合成输入或有权分享的最小样例。
