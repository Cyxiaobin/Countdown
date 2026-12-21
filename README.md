<p align="center">
  <img src="docs/logo.svg" alt="Countdown Logo" width="110" height="110" />
</p>

<h1 align="center">Countdown</h1>

<p align="center">
  <strong>面向会议发言、路演演讲、竞赛答辩与大屏投影场景的轻量级 Windows 桌面倒计时器</strong>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB.svg" alt="Python 3.10+" /></a>
  <a href="https://doc.qt.io/qtforpython-6/"><img src="https://img.shields.io/badge/GUI-PySide6%20(Qt%206)-41CD52.svg" alt="PySide6" /></a>
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg" alt="Windows 10/11" />
</p>

---

基于 **Python 3 + PySide6 (Qt 6)** 开发，支持**倒计时结束后自动计超时（Overtime）**、**手机公网扫码遥控**、多形态置顶悬浮窗口、5 套独立方案与系统级全局快捷键控制。

## 界面效果图

### 1. 主界面（运行态 vs 超时计时态）

| 倒计时运行中 | 倒计时结束 · 自动计超时（Overtime） |
| :---: | :---: |
| ![主界面运行态](docs/screenshots/main-running.png) | ![主界面超时态](docs/screenshots/main-overtime.png) |

### 2. 全屏投影模式（运行态 vs 超时提醒态）

| 全屏倒计时（含 9 格动态进度条） | 全屏超时高亮提醒（纯净无遮挡） |
| :---: | :---: |
| ![全屏运行态](docs/screenshots/fullscreen-running.png) | ![全屏超时态](docs/screenshots/fullscreen-overtime.png) |

### 3. 普通悬浮工具条 & 特大悬浮工具条（始终置顶）

![工具条模式](docs/screenshots/toolbar-modes.png)

### 4. 手机公网遥控（Cloudflare HTTPS 隧道）

<p align="center">
  <img src="docs/screenshots/remote-dialog.png" alt="手机公网遥控控制台" width="540" />
</p>

### 5. 选项设置、全局热键与关于界面

| 5 套方案与超时选项设置 | 11 组全局热键设置 |
| :---: | :---: |
| ![选项设置界面](docs/screenshots/option-dialog.png) | ![全局热键设置界面](docs/screenshots/hotkey-dialog.png) |

<p align="center">
  <img src="docs/screenshots/about-dialog.png" alt="关于界面" width="460" />
</p>

---

## 核心特性

- **四种显示形态，随时切换**
  - **主界面（Main）**：自定义无边框暗色界面，实时展示当前时间、开始时间、预计结束时间、设定时长与大字号计时屏；双击标题栏可自定义窗口标题，双击时间文字可自定义配色。
  - **普通悬浮工具条 / 特大悬浮工具条（Toolbar / MaxToolbar）**：始终置顶、无边框可拖动，适配 PPT 演示与讲台远距离查看。
  - **纯净全屏投影模式（FullScreen）**：自适应大屏高 DPI 字体、9 格动态进度指示动画、底部可自定义会场信息文字。
- **手机公网扫码遥控（无需安装手机 App）**
  - 本地仅绑定回环 `127.0.0.1`（免 Windows 防火墙弹窗），通过免费免注册的 **Cloudflare Quick Tunnel** 一键生成带 128-bit 随机密钥的公网 HTTPS 二维码（同时支持填写自定义 frp / cpolar / ngrok 公网域名）。
  - 手机任意网络（4G / 5G / Wi-Fi）微信或浏览器扫码即控，基于 SSE 毫秒级同步大屏读数，支持：**开始 / 暂停 / 复位（二次确认防误触）**、**6 档临时加减时间（`-5分 / -1分 / -30秒 / +30秒 / +1分 / +5分`，超时态加时可平滑拉回正常倒计时）**、**手动提示音 + 电脑数字闪烁提醒**、一键切换电脑视图与方案 1–5。
  - 电脑端支持一键下载 `cloudflared` 组件、查看在线手机数量、刷新密钥踢出旧设备，关闭遥控即销毁隧道。
- **倒计时结束自动计超时（Overtime）**
  - 方案级开关（默认开启）：倒计时归零瞬间正常播放终止音、执行窗口切换与抖动提醒，随后无缝进入超时正向计时（`+00:00:01` 起）。
  - 4 种视图同步切换为醒目超时高亮样式与独立超时配色；超时阶段仍支持**暂停 / 继续**与**复位**。
- **5 套独立预设方案**
  - 每套方案独立保存总时长、计时方向（倒计时 / 正计时）、最多 5 组提示时刻、提示音/终止音路径、开始与结束后的自动窗口切换策略及各界面独立文字颜色。
- **11 组 Windows 全局热键**
  - 基于 Win32 `RegisterHotKey` 实现，即使焦点在 PPT 或其他软件中也能全局控制开始、暂停/继续、复位、切换视图及切换方案 1–5；支持冲突检测与重复键拦截。
- **高精度无漂移引擎 & 音频容错**
  - 基于 `time.monotonic()` 单调时钟驱动，长时间计时零累积漂移；窗口抖动采用非阻塞异步动画。
  - 音频路径支持自动回退查找程序目录 `Wav/`，缺失时静默跳过不中断演示。

---

## 快速开始

### 环境要求
- Windows 10 / 11
- Python 3.10+

### 安装依赖并运行

```powershell
git clone https://github.com/Cyxiaobin/Countdown.git
cd Countdown
pip install -r requirements.txt
python main.py
```

### 运行测试

```powershell
python -m unittest discover -s tests -v
```

### 打包为 Windows 绿色便携版 `.exe`

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

打包完成后，成品位于 `dist\倒计时器\` 目录，包含 `倒计时器.exe`、可编辑的 `config.ini` 与 `Wav\` 音频文件夹，可直接压缩分发，无需目标电脑安装 Python。

---

## 默认快捷键（可在「全局热键设置」中自定义）

| 功能 | 默认快捷键 |
|---|---|
| 开始计时 | `F5` |
| 复位计时 | `F6` |
| 工具条模式 | `F7` |
| 全屏模式 | `F8` |
| 普通主界面 | `F9` |
| 暂停 / 继续 | `SpaceBar` |
| 切换计时方案 1–5 | `Num1` – `Num5` |

> 提示：在任意界面**右键点击**可打开完整快捷菜单；**双击时间数字**可修改当前界面的字体颜色。

---

## 项目结构

```text
Countdown/
├── main.py                  # 程序入口
├── app_controller.py        # 全局状态与多窗口总控
├── config.ini               # 配置文件（支持 UTF-8 / GB18030）
├── build.ps1                # PyInstaller 打包脚本
├── Wav/                     # 内置开源合成提示音 / 终止音
├── docs/
│   ├── logo.svg             # 项目 Logo
│   └── screenshots/         # 界面效果图
├── core/
│   ├── models.py            # 数据模型与状态枚举
│   ├── config_manager.py    # INI 配置读写与颜色转换
│   ├── timer_engine.py      # 单调时钟计时状态机（含 Overtime 与临时加减时）
│   ├── audio_player.py      # 异步 WAV 播放与路径回退
│   ├── hotkey_manager.py    # Win32 全局热键管理
│   ├── remote_server.py     # 本地回环 HTTP + SSE 实时推送与 Token 鉴权
│   ├── tunnel_manager.py    # Cloudflare Quick Tunnel 管理与一键下载
│   └── qr_generator.py      # 轻量级 SVG/QPixmap 二维码生成
├── ui/
│   ├── assets.py            # 矢量图标、主题样式与抖动动画
│   ├── main_window.py       # 主界面
│   ├── toolbar_window.py    # 普通 / 特大悬浮工具条
│   ├── fullscreen_window.py # 全屏投影界面
│   ├── remote_dialog.py     # 电脑端手机公网遥控控制台
│   ├── remote_web.py        # 手机端内联竖屏遥控单页应用
│   ├── option_dialog.py     # 5 套方案选项设置
│   ├── hotkey_dialog.py     # 11 组全局热键设置
│   ├── context_menu.py      # 右键快捷菜单
│   └── about_dialog.py      # 关于窗口
└── tests/                   # 单元测试与集成测试
```

---

## License

MIT License © 2026 **Courteous**
