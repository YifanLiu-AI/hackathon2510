# 运行和验证手势控制

[返回首页](../README.md) · [需求与验收](PRD.md) · [实机检查表](#实机检查表) · [自动测试](#自动测试) · [HTTP 接口](#http-接口)

## 摄像头控制台

在要控制的桌面电脑上准备摄像头、Git、[uv](https://docs.astral.sh/uv/) 和浏览器。以下命令适用于 macOS、Linux 终端和 Windows PowerShell。已有源码时直接进入仓库根目录，从第三行开始。

```bash
git clone https://github.com/YifanLiu-AI/hackathon2510.git
cd hackathon2510
uv sync --locked --python 3.11
uv run --locked --python 3.11 python app.py doctor
uv run --locked --python 3.11 python app.py
```

打开 [http://127.0.0.1:5000](http://127.0.0.1:5000)，在控制台点「启动摄像头」。第一次使用时，请允许运行 Python 的程序访问摄像头。画面来自运行服务的电脑。

常规 `doctor` 检查配置和 SQLite 路径，摄像头显示 `skipped` 表示没有请求设备。要单独测试 OpenCV 能否打开摄像头，先停掉服务，再运行以下命令。

```bash
uv run --locked --python 3.11 python app.py doctor --check-camera
```

## 实机检查表

先准备一个空白文档和一份有两页以上的幻灯片。操作前把目标应用切到前台。如果操作没有生效，回到控制台核对画面、帧率和手势反馈。

| 检查项 | 操作 | 预期 |
| --- | --- | --- |
| 预览 | 两个控制开关都保持关闭。移动食指，用拇指轻碰中指尖再松开 | 能看见手部骨架和点击反馈，桌面不会收到输入 |
| 指针 | 点「启用鼠标」。松开手指，把光标移到空白文档上 | 光标跟随食指，方向不对时可翻转画面 |
| 点击 | 用拇指分别触碰中指尖和中指中间关节，每次触碰后松开 | 先定位插入点，再弹出右键菜单 |
| 连续握拳 | 把光标移到文档里的一个单词上，快速握拳两次，中间松开 | 系统只收到一次双击，不多发一次单击 |
| 键盘 | 把捏合绑定到 `right`，点「保存配置」。只启用键盘，切到幻灯片放映窗口，再捏合并松开 | 放映前进一步。食指移动不会拖动光标 |
| 停止 | 回到控制台按 `Esc`，再试一次捏合 | 两个控制开关关闭。结束后点「停止摄像头」 |
| 保存 | 重启服务，再次打开「手势配置」 | 捏合绑定仍为 `right`，实际输出仍需手动启用 |

### 控制台快捷键

控制台窗口处于前台时，`Ctrl+C` 切换摄像头，`Ctrl+M` 切换鼠标，`Ctrl+F` 翻转画面，`Ctrl+S` 切换设置面板。macOS 可用 `Command` 代替 `Ctrl`。键盘控制启用时，控制台暂停可能与手势输出冲突的组合键，请使用界面按钮。`Esc` 需要控制台获得焦点。

## 调整手势

在「手势配置」中选预设，再单独改动作，最后点「保存配置」。进入配置时会暂停控制。保存后重新启用需要的设备，伸出食指回到无动作姿势，再做下一个手势。动作保存到 [SQLite](../src/waytoagi_gesture/settings_store.py)，也可以用下文的 HTTP 接口读取配置。

| 姿势 | 配置字段 | 默认绑定 |
| --- | --- | --- |
| 握拳、连续握拳 | `fist`、`double_fist` | `left_click`、`double_click` |
| 剪刀手、点赞 | `peace`、`thumb_up` | `right_click`、`scroll_up` |
| 拇指碰食指尖 | `pinch` | `ctrl+c` |
| 拇指碰中指尖、碰中指中间关节 | `middle_tip`、`middle_mid` | `left_click`、`right_click` |
| 三指、张掌、拇指向下、伸小拇指 | `three`、`palm`、`thumb_down`、`pinky` | 均为 `none` |

鼠标动作有 `left_click`、`right_click`、`double_click`、`scroll_up`、`scroll_down`。`none` 表示关闭这个绑定。

按键可以单独使用，例如 `space`、`right`、`pagedown`、`f5`、`playpause`。组合键在主键前加一到三个不同的修饰键，支持 `ctrl`、`shift`、`alt`、`command` 和 `win`。例如 `ctrl+shift+s`、`command+c`。可以在[手势识别与按键表](../src/waytoagi_gesture/gestures.py)中查阅完整列表。系统和目标应用决定具体键位是否生效。

### 误触时先改哪一项

手势识别使用 MediaPipe 的 21 个关键点。拇指尖为 4，食指尖为 8，中指尖为 12，中指中间关节为 10。接触阈值使用归一化画面上的二维距离。数值越小，两点要靠得越近才算接触。

| 想调整什么 | 参数 | 默认值 | 范围 |
| --- | --- | ---: | --- |
| 捏合太容易触发 | `pinch_threshold` | 0.05 | 0.01 至 0.15 |
| 拇指碰中指尖或关节时识别偏松 | `left_threshold`、`right_threshold` | 各 0.05 | 0.01 至 0.15 |
| 两次不同动作之间需要留出更多时间 | `cooldown` | 0.3 秒 | 0 至 2 秒 |
| 连续握拳的两次动作总被拆开 | `double_click_window` | 0.4 秒 | 0.2 至 1 秒 |
| 一次滚动太远 | `scroll_amount` | 3 | 1 至 10 的整数 |

先把完整手掌移入画面，避开强背光。捏合或握拳后，伸出食指稍停一下，再做下一次。程序需要连续看到至少 50 毫秒的无动作姿势来确认松开。稳定在每秒 15 帧时需要 2 帧，每秒 30 帧时需要 3 帧。偶尔有一帧没认出来，保持捏合也只会翻一页。拇指碰中指的两种鼠标点击仍在接触时触发。

要测试连续握拳，两次之间必须松开。调整冷却时间和连续握拳的判定窗口时，每次只改一项。

## 指针手感

控制台「设置」中有三个滑块。

| 设置 | 字段 | 默认值 | 范围 | 操作建议 |
| --- | --- | ---: | --- | --- |
| 跟随速度 | `smoothing` | 0.3 | 0.1 至 0.9 | 停不稳时降低，跟不上手时提高 |
| 中心增稳 | `power_factor` | 2.0 | 1.0 至 3.0 | 屏幕中央难以细调时提高 |
| 边缘加速 | `edge_boost` | 1.5 | 1.0 至 3.0 | 指针够不到四角时提高 |

在归一化画面中心半径 0.05 内，光标停在原位。半径小于 0.3 时采用幂函数压低位移，超过后加快边缘移动。`smoothing=0.3` 表示每帧向目标走完剩余距离的 30%，再向零取整。计算见[指针映射](../src/waytoagi_gesture/mapping.py)。

想比较参数时，从「设置」打开「轨迹调参」。[单文件工具](../src/waytoagi_gesture/static/gesture_config.html)也能单独打开，用模拟指尖坐标比较抖动、跟随时间和边缘可达范围。在「轨迹采样区」按住拖动可录入最多 15 秒的轨迹。用键盘聚焦采样区后，方向键每次增加一帧，按住 Shift 加大步幅。播放或拖动进度条，逐帧对照指尖、目标、光标和目标差值。它导出的 JSON 只保存三个指针参数。手势与键盘映射留在本机数据库中。

以下命令先检查[示例设置](../examples/steady.json)，再把示例写入单独的数据库。`--save` 会修改指定数据库，请为练习单独选文件。

```bash
uv run --locked --python 3.11 python app.py profile examples/steady.json
uv run --locked --python 3.11 python app.py profile examples/steady.json --save data/practice.db
```

## 启动选项

[AppConfig](../src/waytoagi_gesture/config.py) 从进程环境读取下列值。启动后要调整环境变量，请先停止服务。

| 变量 | 默认值 | 用途 |
| --- | --- | --- |
| `HOST`、`PORT` | `127.0.0.1`、`5000` | 服务地址与端口。键鼠控制仅限本机 |
| `CAMERA_INDEX` | `0` | 摄像头序号 |
| `FRAME_WIDTH`、`FRAME_HEIGHT`、`FRAME_FPS` | `1280`、`720`、`30` | 请求的采集分辨率和帧率 |
| `DISABLE_MOUSE`、`DISABLE_KEYBOARD` | `0`、`0` | 设为 `1` 可分别禁止系统鼠标和键盘输出。两项初始均未启用 |
| `SETTINGS_DB_PATH` | `data/waytoagi.db` | 指针设置和手势配置的 SQLite 路径 |
| `CORS_ORIGIN` | 同源 | 指定控制台来源时使用完整地址和端口 |
| `SECRET_KEY` | 启动时随机生成 | Flask 会话设置 |

只看识别结果时可以关闭两种系统输入。下面的命令仍使用摄像头预览。

**macOS 或 Linux**

```bash
DISABLE_MOUSE=1 DISABLE_KEYBOARD=1 uv run --locked --python 3.11 python app.py
```

**Windows PowerShell**

```powershell
$env:DISABLE_MOUSE = "1"
$env:DISABLE_KEYBOARD = "1"
uv run --locked --python 3.11 python app.py
```

上面的 PowerShell 设置会留在当前终端会话。需要启用控制时，换一个新窗口，或把两项改回 `"0"` 后重新启动。

## HTTP 接口

浏览器控制台和 Python 服务使用同一套 [Flask 接口](../src/waytoagi_gesture/web.py)。实时画面通过 Socket.IO 的 `video_frame` 事件传递。控制台从本机加载 [Socket.IO 4.7.2 客户端](../src/waytoagi_gesture/static/vendor/socket.io.min.js)（[MIT](../src/waytoagi_gesture/static/vendor/LICENSE)），安装好依赖后可断网使用。

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | `/healthz` | 查看服务与摄像头状态 |
| GET | `/api/controls` | 查看鼠标与键盘是否可用、是否已启用 |
| POST | `/api/camera/start`、`/api/camera/stop` | 启动或停止摄像头 |
| POST | `/api/mouse/toggle`、`/api/keyboard/toggle` | 分别切换鼠标与键盘控制 |
| POST | `/api/controls/disarm` | 同时停用两种桌面输入 |
| GET、PUT | `/api/gestures` | 读取及保存手势配置 |
| GET、POST | `/api/settings` | 读取或更新三个指针参数 |
| POST | `/api/settings/flip` | 切换镜像方向 |

## 常见问题

- **找不到 `mediapipe.solutions`。** 服务使用 [MediaPipe Hands](https://github.com/google-ai-edge/mediapipe/blob/v0.10.21/mediapipe/python/solutions/hands.py)。[项目锁文件](../uv.lock)固定了 MediaPipe 0.10.21 和提供 `cv2` 的 OpenCV 版本。请从项目根目录按本文开头的命令安装和启动，避免误用系统 Python。
- **摄像头启动失败。** 先退出正在使用相机的软件，检查系统权限和 `CAMERA_INDEX`，再运行带 `--check-camera` 的自检。
- **能看见动作，但桌面没有响应。** 确认刚修改配置后已重新启用对应设备。检查程序是否运行在目标电脑的桌面会话中，确认控制台显示设备可用。macOS 上检查运行程序的辅助功能权限。
- **媒体预设提示「本机不支持」。** macOS 和 Linux X11 上可能无法发送 `playpause` 或 `nexttrack`。发送前会检查每个按键。只要其中一个不可用，整组按键都不会发出，控制台会提示具体键名并暂停键鼠。原绑定保持不变。打开「手势配置」，按播放器的快捷键设置修改捏合或三指动作，保存后重新启用键盘。比如播放器支持空格暂停时，可把 `playpause` 换成 `space`。
- **发出了按键，应用却没反应。** 先用实体键盘在目标应用里试同一个快捷键。检查窗口焦点、操作系统修饰键和应用热键设置。部分键位依赖系统支持。
- **5000 端口被占用。** 把 `PORT` 设为 `5050` 后重启，访问 [http://127.0.0.1:5050](http://127.0.0.1:5050)。原先若指定了 `CORS_ORIGIN`，也要同步端口。

## 自动测试

运行 [CI](../.github/workflows/ci.yml) 使用的无设备检查，准备 uv 和 Node.js 22 或更新版本。在仓库根目录运行 `make check`。没有 Make 时，可以分别运行以下命令。

```bash
uvx ruff@0.17.8 check app.py src tests scripts
uv run --no-project --python 3.11 --with pytest==8.4.2 --with Flask==3.1.2 --with Flask-SocketIO==5.5.1 --with Flask-Cors==6.0.1 python -B -m pytest -p no:cacheprovider -q
node --test tests/practice.test.cjs tests/controller.test.cjs
python3 scripts/build_practice.py --check
node scripts/preview.cjs --check
```

[测试目录](../tests/)中的自动用例使用模拟输入、临时数据库和 Flask 测试客户端。[手势时序测试](../tests/test_gestures.py)模拟每秒 15 帧和 30 帧下的单帧误判、卡顿、再次捏合和连续握拳。[键鼠适配器测试](../tests/test_service.py)用模拟模块检查组合键顺序和不支持的键位。

调参工具的[逐帧比对](../tests/test_practice.py)使用三条合成轨迹和三种速度。调整[调参页面源码](../src/waytoagi_gesture/practice/)后，运行 `python3 scripts/build_practice.py` 和 `node scripts/preview.cjs` 同步输出。

## 容器与打包

[Compose](../docker-compose.yml) 使用 Linux 主机的 `/dev/video0`，映射端口到 `127.0.0.1:5000`，在 `./data` 保存设置。运行 `docker compose up --build` 启动。演示识别结果时可以用容器。实际操作桌面时，请按本文开头的方式在宿主机运行程序。

运行 `python3 scripts/release_bundle.py` 或 `make release-bundle`，在 `dist/` 生成 ZIP、tar.gz、调参页面和 SHA-256 清单。[打包脚本](../scripts/release_bundle.py)只收录指定源码、文档、示例与测试，个人设置库留在本机。
