# WayToAGI Gesture Control

**用摄像头识别手势，控制电脑的鼠标和键盘。** 伸出食指移动光标，拇指碰一下中指尖就能点击。演讲时，把「拇指和食指捏合」绑定到方向键，站在屏幕旁也能翻页。

[![CI](https://github.com/YifanLiu-AI/hackathon2510/actions/workflows/ci.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2510/actions/workflows/ci.yml) [![Python 3.10–3.12](docs/badges/python.svg)](pyproject.toml) [![MIT](docs/badges/license.svg)](LICENSE)

[启动控制台](#启动控制台) · [手势对照表](#手势对照表) · [设置快捷键](#设置快捷键) · [安装和排错](docs/REPRODUCE.md) · [需求与验收](docs/PRD.md)

![手势控制示意图。摄像头识别手指姿势，控制电脑上的指针、点击与快捷键](docs/demos/controls.svg)

## 启动控制台

准备一台有摄像头的电脑，安装 [uv](https://docs.astral.sh/uv/)。在要操作的电脑上打开终端，运行以下命令。

```bash
git clone https://github.com/YifanLiu-AI/hackathon2510.git
cd hackathon2510
uv sync --locked --python 3.11
uv run --locked --python 3.11 python app.py
```

1. 打开 [本机控制台](http://127.0.0.1:5000)，点 **启动摄像头**。让整只手入镜。看到手上的 21 个关键点后，试试移动食指、用拇指碰中指尖再松开。
2. 看画面里的识别结果。方向不顺手时点 **翻转画面**。这时电脑还不会执行点击或按键。
3. 想用手指点按钮，点 **启用鼠标**。想发快捷键，点 **启用键盘**。两项可以单独开关。每次启用或手部重新入镜后先伸出食指，再做手势。做完先松开，再做下一次。
4. 要暂停操作，回到控制台按 `Esc`。结束时点 **停止摄像头**，再回到终端按 `Ctrl+C` 退出服务。

## 手势对照表

| 手怎么动 | 默认动作 |
| --- | --- |
| 移动食指尖 | 移动光标 |
| 拇指尖碰中指尖 | 左键单击 |
| 拇指尖碰中指中间的关节 | 右键单击 |
| 握拳一次 | 左键单击 |
| 握拳、松开、再握拳 | 双击，默认间隔不超过 0.4 秒 |
| 食指与中指比出 V 字 | 右键单击 |
| 竖起拇指 | 向上滚动 |
| 拇指和食指捏合 | 发送 `Ctrl+C`，在多数 Windows 和 Linux 编辑器中可复制选中的文字 |

握一次拳后，程序会等一小会儿，看你是否还会握第二次。想立即单击，直接让拇指碰中指尖。三指、张掌、拇指向下和单独伸出小拇指也能绑定动作，默认留空。

## 设置快捷键

**试一次隔空翻页。** 打开一份两页以上的演示文稿，在控制台点 **手势配置**。在「捏合」一行选「快捷键」，填入 `right`（右方向键），点 **保存配置**。点 **启用键盘**，再切到幻灯片放映窗口。把拇指和食指捏合一次，再松开，幻灯片就会收到一次右方向键。只想翻页时，可以一直关着鼠标控制。

| 选择预设 | 捏合时发送 | 可以用来做什么 |
| --- | --- | --- |
| 默认 | `ctrl+c` | 复制已选中的文字 |
| 浏览器 | `ctrl+tab` | 切换到下一个标签页 |
| 媒体 | `playpause` | 播放或暂停 |
| 生产力 | `ctrl+s` | 保存正在编辑的文档 |

快捷键由当前应用解释。macOS 上想复制文字，可把绑定改成 `command+c`。如果控制台提示本机不支持 `playpause`，试试播放器自己的暂停键。例如，播放器支持空格暂停时，把「捏合」改成 `space`，再切回播放器。

在 **手势配置** 中还能调接触阈值、冷却时间和滚动量。配置保存在本机 SQLite 数据库，保存后需要重新启用想用的控制项。

## 工作原理

[OpenCV](https://github.com/opencv/opencv) 读取摄像头画面，[MediaPipe Hands](https://github.com/google-ai-edge/mediapipe) 找出手部关键点。Python 将食指位置映射到屏幕坐标，识别手势并查找绑定。启用控制后，PyAutoGUI 在当前桌面执行相应操作。浏览器通过 Flask 和 Socket.IO 显示实时画面、帧率和动作反馈。

| 想了解什么 | 从哪里看 |
| --- | --- |
| 一帧画面怎样变成一次点击 | [摄像头服务](src/waytoagi_gesture/service.py) · [手势识别](src/waytoagi_gesture/gestures.py) · [光标映射](src/waytoagi_gesture/mapping.py) |
| 如何接入自己的控制台 | [Web 接口](src/waytoagi_gesture/web.py) · [控制台源码](src/waytoagi_gesture/static/) |
| 如何复现和测试 | [环境锁文件](uv.lock) · [自动测试](tests/) · [复现指南](docs/REPRODUCE.md) |

## 项目起源

这是我第一次参加黑客松的作品，诞生于 2025 年 10 月 26 日的 WaytoAGI 广州站。谢谢 [@FILPPED-jin](https://github.com/FILPPED-jin) 的帮助和鼓励，让我的第一次黑客松有了这么好的回忆。

[比赛原版（`test` 分支）](https://github.com/YifanLiu-AI/hackathon2510/tree/db4b539ff93be09cde3a4c23585e15519c6face0)实现了食指移动和拇指碰中指点击。当前版本补齐了[原始设计](https://github.com/YifanLiu-AI/hackathon2510/blob/db4b539ff93be09cde3a4c23585e15519c6face0/README.md)中列出的五种核心手势、四套预设与自定义快捷键。

[比赛版界面源码](https://github.com/YifanLiu-AI/hackathon2510/blob/db4b539ff93be09cde3a4c23585e15519c6face0/static/index.html) · [MIT 许可证](LICENSE)
