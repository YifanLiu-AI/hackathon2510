# 从轨迹复现到摄像头演示

[返回首页](../README.md) · [需求与验收](PRD.md) · [示例设置](../examples/steady.json)

所有命令都从仓库根目录运行。只想试手感的话，双击 [gesture_config.html](../src/waytoagi_gesture/static/gesture_config.html) 即可。把这一个文件带到另一台电脑，浏览器也能独立打开。

## 核对离线页面

Python 3.10+ 和 Node.js 22+ 即可，不需要摄像头或 npm 包。

```bash
python3 -B scripts/test.py
```

这条命令先核对页面与源码、README 示意图与示例数据，再跑 Python 标准库测试和 Node 内置测试。看到两个测试组都通过，即可用样例继续试。要单独更新页面和示意图，修改 [practice](../src/waytoagi_gesture/practice/) 的源文件后执行下面两条命令。

```bash
python3 scripts/build_practice.py
node scripts/preview.cjs
```

想复查原有配置、数据库测试及 Web 接口，可用项目的 [Makefile](../Makefile) 与 [uv](https://docs.astral.sh/uv/) 运行 `make check`。首次运行会准备测试工具和 Flask 依赖。没有 Make 时，使用下面的命令。

```bash
uvx ruff@0.17.8 check app.py src tests scripts
uv run --no-project --python 3.11 --with pytest==8.4.2 --with Flask==3.1.2 --with Flask-SocketIO==5.5.1 --with Flask-Cors==6.0.1 python -B -m pytest -p no:cacheprovider -q
node --test tests/practice.test.cjs
python3 scripts/build_practice.py --check
node scripts/preview.cjs --check
```

HTTP 测试通过 Flask 测试客户端和内存中的替代服务运行，SQLite 位于测试目录。缺少 Flask 依赖时，直接运行 pytest 会跳过 HTTP 用例。完整环境和版本见 [CI](../.github/workflows/ci.yml)。

## 三项手感指标

练习台把归一化指尖坐标换算到 1280 × 720 的模拟平面，每秒 30 帧。示例、手绘和比较数字分别使用自己的输入。换一条手绘轨迹时，比较数字使用的三组固定动作保持不变。

| 项目 | 固定动作 | 算法 |
|---|---|---|
| 抖动 | 在横向 72%、纵向 46% 附近小幅晃动 90 帧 | 丢掉前 30 帧，用后 60 帧光标到平均位置的均方根距离，单位为像素 |
| 跟上目标 | 指尖从横向 20% 跳到 80%，纵向始终为 50% | 以跳变后的第一帧为 1，找首次走完 95% 映射距离的帧 |
| 向右能到 | 指尖横向 88%、纵向 50% | 目标横坐标除以宽度，在平滑前读数 |

将 `smoothing` 设为 0.3，光标每帧朝目标移动剩余距离的 30%，再向零取整。归一化坐标到中心的距离小于 0.05 时停留，距离小于 0.3 时通过 `power_factor` 压低移动幅度，超出后用 `edge_boost` 加快边缘移动。

[浏览器模型](../src/waytoagi_gesture/practice/model.js) 和 [Python 映射](../src/waytoagi_gesture/mapping.py) 用同一套规则。[逐帧测试](../tests/test_practice.py) 对照三条轨迹和三个速度下的 1,491 组坐标。真实设备若改变画面比例、屏幕尺寸或处理帧率，体感也会改变。

## 带走设置

| 字段 | 默认值 | 范围 |
|---|---:|---:|
| `smoothing` | 0.3 | 0.1 到 0.9 |
| `power_factor` | 2.0 | 1.0 到 3.0 |
| `edge_boost` | 1.5 | 1.0 到 3.0 |

下载的 JSON 只包含上表字段。练习台和 `profile` 命令会拒绝多余或缺失的字段、数字字符串、超出范围的数值及大于 4 KiB 的文件。以下第一行只检查，第二行把参数保存到一个单独的示例数据库。

```bash
python3 app.py profile examples/steady.json
python3 app.py profile examples/steady.json --save data/practice.db
```

检查成功返回 0，读取或解析失败返回 1。请给 `--save` 指定专用的设置库。要让服务使用这个示例库，启动前把 `SETTINGS_DB_PATH` 设为 `data/practice.db`。也可以从本机控制台进入练习台，按「读控制台设置」或「应用到控制台」。双击 HTML 时只显示文件操作。

## 摄像头控制台

在有摄像头的桌面系统上安装 Python 3.11 与 uv。先做无设备检查，再按需使用 `--check-camera` 测试摄像头。常规 `doctor` 会检查配置和 SQLite 路径，摄像头显示 `skipped` 表示未请求设备。

```bash
uv sync --locked --python 3.11
uv run --locked --python 3.11 python app.py doctor
```

**macOS 和 Linux**

```bash
HOST=127.0.0.1 PORT=5000 CORS_ORIGIN=http://127.0.0.1:5000 DISABLE_MOUSE=1 uv run --locked --python 3.11 python app.py
```

**Windows PowerShell**

```powershell
$env:HOST = "127.0.0.1"
$env:PORT = "5000"
$env:CORS_ORIGIN = "http://127.0.0.1:5000"
$env:DISABLE_MOUSE = "1"
uv run --locked --python 3.11 python app.py
```

1. 打开 [本机控制台](http://127.0.0.1:5000)。控制台加载 Socket.IO 客户端需要联网。离线练习台不依赖该客户端。
2. 点击「启动摄像头」，检查画面、手部骨架和点击提示。识别两只手时，只用第一只手做手势判断。
3. 从「手势练习台」读回或导入设置，保存后切回控制台查看。也可以在「设置」里直接调滑块。看到「未保存」时先检查数据库路径，再点「重新保存」。
4. 预览结束请停止摄像头。若确实要控制本机鼠标，先退出服务，确认画面和手势稳定，再将上方命令里的 `DISABLE_MOUSE` 改为 `0` 并重新运行。启动摄像头后仍需手动点「启用鼠标」。结束前先停用鼠标，再停止摄像头。

### 常见问题

- 提示 `mediapipe.solutions` 不存在。摄像头控制使用 [MediaPipe 0.10.21](https://pypi.org/project/mediapipe/0.10.21/) 提供的 [Hands 接口](https://github.com/google-ai-edge/mediapipe/blob/v0.10.21/mediapipe/python/solutions/hands.py)。在项目目录用 `uv sync --locked --python 3.11` 还原环境。[锁文件](../uv.lock) 只选择一套 `opencv-contrib-python`，避免多个 OpenCV 包争用 `cv2`。Python 3.10 至 3.12 可用，推荐 3.11。
- 控制台看不到视频。确认进程有摄像头权限、端口和 `CORS_ORIGIN` 与浏览器地址一致，设备没有被其他程序占用。切换 `CAMERA_INDEX` 后重启。
- 画面方向不一致。试用「翻转画面」。练习台使用的是翻转后所对应的指尖坐标。
- 鼠标没动。先确认是否在演示模式，以及食指有没有进入中心的停留区。没有可用的桌面后端时，服务会退回演示模式。

### 环境变量

[AppConfig](../src/waytoagi_gesture/config.py) 读取进程环境。请在启动前传入变量。下表列出本机启动的默认值，演示建议使用上面的本机设置。

| 环境变量 | 默认值 | 用途 |
|---|---|---|
| `HOST`、`PORT` | `127.0.0.1`、`5000` | 监听地址与端口 |
| `CAMERA_INDEX` | `0` | 摄像头序号 |
| `FRAME_WIDTH`、`FRAME_HEIGHT`、`FRAME_FPS` | `1280`、`720`、`30` | 请求的采集分辨率与帧率 |
| `CORS_ORIGIN` | 同源 | 如果单独设置，请填控制台的完整地址和端口 |
| `SETTINGS_DB_PATH` | `data/waytoagi.db` | 保存三个参数的 SQLite 文件 |
| `DISABLE_MOUSE` | `1` | `0` 可手动启用系统鼠标 |
| `SECRET_KEY` | 每次启动随机生成 | Flask 会话设置 |

### HTTP 接口

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/healthz` | 查看运行状态 |
| GET | `/gesture_config.html` | 打开单文件练习台 |
| GET | `/api/settings` | 获取运行参数 |
| POST | `/api/settings` | 更新一项或多项参数，返回实际保存的值 |
| POST | `/api/camera/start`、`/api/camera/stop` | 启停摄像头 |
| POST | `/api/mouse/toggle` | 切换控制开关 |
| POST | `/api/settings/flip` | 切换镜像 |

HTTP 更新接受部分字段。例如提交 `{"smoothing": 0.7}` 保留另两项。为兼容原有客户端，数值会限制在对应范围内。格式错误返回 400，数据库写入失败返回 500。任一字段无效时整批不写入。实时画面通过 Socket.IO 的 `video_frame` 事件发送，包含 `image`、`gesture` 和 `fps`。

## 容器与打包

[Compose](../docker-compose.yml) 用于配置了 `/dev/video0` 映射的 Linux 主机，将端口映射到 `127.0.0.1:5000`。数据库保存在主机的 `data/` 目录。`make docker-build` 构建镜像，`make docker-run` 或 `docker compose up --build` 启动。容器中的鼠标后端默认禁用。演示只用本机受信任的网络，避免向其他设备公开摄像头和控制端口。

用 `python3 scripts/release_bundle.py` 或 `make release-bundle` 生成 `dist/` 中的 ZIP、tar.gz、单文件练习台和 SHA-256 清单。打包只选择[明确列出的源文件](../scripts/release_bundle.py)，不收录本地数据库、环境文件和个人导出记录。改动前先执行 `make check`，再检查打包后的目录和设置样例。
