# WayToAGI Gesture Control

**用普通摄像头，把一只手变成鼠标。** 食指移动光标，拇指碰中指的不同位置触发左键或右键。浏览器控制台显示手部关键点、点击反馈和帧率。

[![CI](https://github.com/YifanLiu-AI/hackathon2510/actions/workflows/ci.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2510/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

![三种手势：移动、左键、右键](docs/gesture-preview.svg)

## 30 秒先看效果

[下载离线交互演示](docs/demo.html)：在 GitHub 文件页点 **Download raw file**，然后用浏览器打开。拖动左侧模拟输入，看右侧光标如何移动；再试左右键按钮。**不需要安装、联网或摄像头，也不会动系统鼠标。** 演示使用合成关键点，不是真机实拍。

| 动作 | 手怎么动 |
| --- | --- |
| 移动 | 移动食指尖 |
| 左键单击 | 拇指尖碰中指尖 |
| 右键单击 | 拇指尖碰中指中节 |

点击后先松开再捏合；保持同一个手势不会持续连点。光标映射加入了中心死区、平滑和边缘加速。

## 本机上手

需要摄像头、[uv](https://docs.astral.sh/uv/) 和桌面浏览器。以下以 macOS / Linux 终端为例：

```bash
git clone https://github.com/YifanLiu-AI/hackathon2510.git
cd hackathon2510
uv venv --python 3.12
uv pip install -r pyproject.toml 'mediapipe==0.10.21'
HOST=127.0.0.1 DISABLE_MOUSE=1 uv run --no-sync python app.py
```

1. 打开 [http://127.0.0.1:5000](http://127.0.0.1:5000)，在页面点 **启动摄像头**。
2. 把一只手放进画面，确认能看到关键点。捏合一次，页面会显示点击反馈；系统鼠标不会动。
3. 需要试系统鼠标时，再停止服务，用相同命令把 `DISABLE_MOUSE` 改成 `0`，重开摄像头后点击 **启用鼠标**。先在空白桌面试，结束时停用鼠标或停止摄像头。

当前代码依赖旧的 `mp.solutions.hands` 接口，因此上面的安装命令固定了 MediaPipe 版本。若没有画面，先检查系统给终端或 Python 的摄像头权限、摄像头是否被占用；如果画面正常但系统鼠标不动，先确认已退出预览模式，macOS 再检查辅助功能权限。

开发检查：

```bash
uv pip install pytest ruff
uv run --no-sync python app.py doctor
uv run --no-sync ruff check app.py src tests
uv run --no-sync pytest -q
```

## 系统架构

```mermaid
graph LR
    Camera[Camera] --> Vision[MediaPipe Hands]
    Vision --> Engine[Gesture Engine]
    Engine --> Mapping[Cursor Mapping]
    Engine --> Click[Click Detection]
    Mapping --> Mouse[Mouse Backend]
    Engine --> Stream[Socket.IO Stream]
    Stream --> Dashboard[Web Dashboard]
    Dashboard --> API[Flask API]
    API --> Store[(SQLite Settings)]
```

## 容器部署

首次试用建议本机运行。容器启动成功不代表它能访问宿主机摄像头或桌面。

构建镜像：

```bash
make docker-build
```

运行容器：

```bash
make docker-run
```

或使用 Compose：

```bash
docker compose up --build
```

## 运行配置

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `HOST` | `0.0.0.0` | 服务监听地址 |
| `PORT` | `5000` | 服务端口 |
| `CAMERA_INDEX` | `0` | 摄像头索引 |
| `FRAME_WIDTH` | `1280` | 视频宽度 |
| `FRAME_HEIGHT` | `720` | 视频高度 |
| `FRAME_FPS` | `30` | 视频帧率 |
| `CORS_ORIGIN` | `*` | CORS 允许来源 |
| `SETTINGS_DB_PATH` | `data/waytoagi.db` | SQLite 配置存储路径 |
| `DISABLE_MOUSE` | `0`（配置示例为 `1`） | `1` 仅显示识别结果，不注入系统鼠标操作 |

## HTTP API

| Method | Path | 说明 |
|---|---|---|
| `GET` | `/healthz` | 健康状态与运行状态 |
| `GET` | `/api/settings` | 读取参数 |
| `POST` | `/api/settings` | 更新参数 |
| `POST` | `/api/camera/start` | 启动摄像头线程 |
| `POST` | `/api/camera/stop` | 停止摄像头线程 |
| `POST` | `/api/mouse/toggle` | 切换鼠标控制开关 |
| `POST` | `/api/settings/flip` | 切换画面镜像 |

## 目录结构

```text
hackathon2510/
├── app.py
├── src/waytoagi_gesture/
│   ├── web.py
│   ├── service.py
│   ├── config.py
│   ├── settings_store.py
│   └── static/
├── docs/                  # 离线演示与手势预览图
├── tests/
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── pyproject.toml
└── LICENSE
```

## Hackathon origins

This was my first hackathon project, built at WaytoAGI Guangzhou on October 26, 2025. Thanks to [@FILPPED-jin](https://github.com/FILPPED-jin), whose kindness and encouragement made it a great first experience.

[View the original version](https://github.com/YifanLiu-AI/hackathon2510/tree/db4b539ff93be09cde3a4c23585e15519c6face0) · [Original web UI source](https://github.com/YifanLiu-AI/hackathon2510/blob/db4b539ff93be09cde3a4c23585e15519c6face0/static/index.html)

## 参考项目

- [MediaPipe](https://github.com/google-ai-edge/mediapipe)
- [OpenCV](https://github.com/opencv/opencv)
- [Flask](https://github.com/pallets/flask)
- [Flask-SocketIO](https://github.com/miguelgrinberg/Flask-SocketIO)

## 发布打包

```bash
make release-bundle
```
