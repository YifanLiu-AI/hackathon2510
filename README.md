# WayToAGI · 手势控制

**抬手指向屏幕上的一个按钮，光标却在边缘抖个不停？** 先用鼠标或手指画个 8，看看哪种速度既跟手又能停稳。找到合适的设置，再接上摄像头，用食指移动光标。

[![CI](https://github.com/YifanLiu-AI/hackathon2510/actions/workflows/ci.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2510/actions/workflows/ci.yml) [![Offline HTML](docs/badges/portable.svg)](src/waytoagi_gesture/static/gesture_config.html) [![Python 3.10–3.12](docs/badges/python.svg)](pyproject.toml) [![MIT](docs/badges/license.svg)](LICENSE)

**[下载手势练习台](https://github.com/YifanLiu-AI/hackathon2510/raw/refs/heads/main/src/waytoagi_gesture/static/gesture_config.html)** · [使用摄像头](#用手势操作) · [复现与开发](docs/REPRODUCE.md) · [项目需求](docs/PRD.md)

[![画个 8 时，橙色虚线代表指尖，绿色实线是光标。默认设置下，从一次大幅移动到接近目标需要 9 帧。](docs/demos/practice.svg)](src/waytoagi_gesture/static/gesture_config.html)

## 先试一条轨迹

1. 保存 `gesture_config.html`，直接用浏览器打开。练习台可以断网使用，无需安装 Python。点「播放」，看绿色光标跟随橙色指尖。
2. 切换「稳一点」和「快一点」，比较同一条线的转弯和收尾。还可以在画板上按住拖动，松手后用进度条逐帧看。
3. 选「试试四边」，把「边缘加速」从 1.5 调到 3.0。指尖停在画面宽度的 88% 时，目标位置从 **92.5%** 移到 **97.1%**。
4. 点「下载设置」。下一次把文件导入练习台，就能继续调。文件里只有三个数字，手绘轨迹随页面关闭而消失。

| 我想要的手感 | 跟随速度 | 停住时的抖动 | 跟上目标 |
|---|---:|---:|---:|
| 稳一点 | 0.1 | 1.6 像素 | 30 帧 |
| 平衡 | 0.3 | 4.6 像素 | 9 帧 |
| 快一点 | 0.7 | 11.6 像素 | 3 帧 |

这些数字来自练习台内置的三组固定动作，用来比较设置。模拟画面为 1280 × 720，每秒 30 帧。测量从指尖坐标开始，摄像头和手部识别的耗时需要单独测量。[查看测量方法](docs/REPRODUCE.md#三项手感指标)

## 用手势操作

准备一台有摄像头的电脑、Git 和 [uv](https://docs.astral.sh/uv/)。首次启动建议用 Python 3.11。先在控制台看手势反馈，保持系统鼠标关闭。

```bash
git clone https://github.com/YifanLiu-AI/hackathon2510.git
cd hackathon2510
uv sync --locked --python 3.11
uv run --locked --python 3.11 python app.py doctor
```

[uv.lock](uv.lock) 已固定摄像头所用的 [MediaPipe Hands](https://github.com/google-ai-edge/mediapipe/blob/v0.10.21/mediapipe/python/solutions/hands.py) 与 OpenCV。默认只在本机打开，鼠标控制默认关闭。在 macOS 或 Linux 上运行以下命令。Windows 请看 [PowerShell 示例](docs/REPRODUCE.md#摄像头控制台)。

```bash
HOST=127.0.0.1 CORS_ORIGIN=http://127.0.0.1:5000 DISABLE_MOUSE=1 uv run --locked --python 3.11 python app.py
```

打开 [本机控制台](http://127.0.0.1:5000)，点「手势练习台」。导入刚才保存的设置，再点「应用到控制台」。返回控制台后，点「启动摄像头」。

| 手势 | 作用 |
|---|---|
| 食指指尖移动 | 决定光标位置，移进中心虚线圈时光标停留 |
| 拇指轻碰中指指尖，再分开 | 左键 |
| 拇指轻碰中指中间的关节，再分开 | 右键 |

`DISABLE_MOUSE=1` 时只演示手势。准备好使用系统鼠标后，先停止摄像头和服务，按[运行说明](docs/REPRODUCE.md#摄像头控制台)单独启用。练习台始终只在画板内显示光标。

## 复查设置或参与开发

已经下载源码？用标准库就能检查[这份偏稳的设置](examples/steady.json)，无需安装相机依赖。

```bash
python3 -B app.py profile examples/steady.json
```

预期输出为 `{"edge_boost": 1.5, "power_factor": 2.0, "smoothing": 0.1}`。要一起核对单文件页面、示意图、配置保存和回放结果，准备 Python 3.10–3.12 与 Node.js 22+ 后执行 `python3 -B scripts/test.py`。

| 目录 | 用途 |
|---|---|
| [practice/](src/waytoagi_gesture/practice/) | 练习台界面、三条样例轨迹和手感测量 |
| [static/](src/waytoagi_gesture/static/) | 单文件练习台和摄像头控制台 |
| [mapping.py](src/waytoagi_gesture/mapping.py) | 真实服务使用的指尖映射与平滑计算 |
| [scripts/](scripts/) | 重建页面、更新示意图、测试和打包 |
| [tests/](tests/) | 浏览器模型与 Python 逐帧对照、SQLite 和 HTTP 测试 |
| [复现指南](docs/REPRODUCE.md) | 环境变量、API、容器、诊断和发布包 |

摄像头模式使用 [MediaPipe Hands](https://github.com/google-ai-edge/mediapipe) 跟踪手部 21 个关键点，[OpenCV](https://github.com/opencv/opencv) 处理画面，[Flask](https://github.com/pallets/flask) 和 [Flask-SocketIO](https://github.com/miguelgrinberg/Flask-SocketIO) 负责控制台。代码以 [MIT](LICENSE) 许可提供。
