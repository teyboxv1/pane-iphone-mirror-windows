<p align="center">
  <img src="handset/web/logo.png" width="128" alt="Pane">
</p>

<h1 align="center">Pane</h1>

<p align="center">
  <b>在 Windows 上投屏并控制 iPhone。</b>
</p>
<p align="center">
  <a href="README.md">English</a> | <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="https://github.com/teyboxv1/pane-iphone-mirror-windows/releases/latest"><img src="https://img.shields.io/badge/download-Pane.exe-0a84ff" alt="Download Pane.exe"></a>
  <img src="https://img.shields.io/badge/platform-Windows-555555" alt="Windows">
  <img src="https://img.shields.io/badge/license-GPL--3.0-555555" alt="GPL-3.0">
</p>

<p align="center">
  <img src="docs/pane.gif" width="900" alt="Pane 在 Windows 上投屏 iPhone">
</p>

Pane 是一款 Windows 上的 iPhone 投屏工具，可以理解为 iPhone 版的 scrcpy：iPhone 或 iPad 的画面显示在电脑上，用鼠标和键盘控制，无需越狱、无需 Mac、手机上不用装任何 App。视频和输入都只留在你自己的电脑上。

实时画面需要 **iOS / iPadOS 27 或更高版本**。在 iOS 26 及更早版本上手机可以连接，但不会发送画面。

它主打：

- **轻量** — 一个便携的 `Pane.exe`，免安装、无需账号
- **画面** — iPhone 显示画面以实时 HEVC 流传输，在浏览器中解码
- **控制** — 鼠标点按和滑动、键盘输入，以及硬件按键
- **隐私** — 无云端、无遥测、无需联网账号
- **自由** — 免费且开源

功能包括：

- USB 有线投屏
- 一次有线配对后可 Wi-Fi 无线投屏
- 点按、长按、拖动和滑动
- 键盘输入，包括 Ctrl+C / Ctrl+V / Ctrl+A / Ctrl+Z 对应的快捷键
- 主屏幕、App 切换器、锁定、Siri、音量、静音、通知中心和控制中心
- 适配、缩放、旋转和全屏触控视图
- 保存 PNG 截图或 WebM 录屏
- 在 Windows 剪贴板和 iPhone 之间复制文本
- 画面卡住时可重启

## 前置条件

iPhone 或 iPad 必须运行 **iOS / iPadOS 27 或更高版本**，这是有画面的最低要求。

必须开启**开发者模式**：*设置 → 隐私与安全性 → 开发者模式*。

在 **iOS 26 及更早版本**上手机仍可连接，触控或键盘输入可能可用，但 Apple 不会发送视频帧，画面保持黑屏。请升级到 iOS 27 或更高版本以获得画面。

你还需要：

- Windows 10 或 Windows 11（64 位）
- 微软商店的 [Apple Devices](https://apps.microsoft.com/detail/9np83lwlpz9k)（或 iTunes），用于 USB 驱动
- Google Chrome 或 Microsoft Edge，Pane 用它作为窗口

首次插线时解锁 iPhone 并点**信任此电脑**。

## 获取应用

**Windows**

从最新 Release 下载 [`Pane.exe`](https://github.com/teyboxv1/pane-iphone-mirror-windows/releases/latest) 并运行。使用可执行文件无需安装 Python。

**从源码运行**

```powershell
git clone https://github.com/teyboxv1/pane-iphone-mirror-windows.git
cd pane-iphone-mirror-windows
pip install -r requirements.txt
python -m handset.server
```

在 Edge 或 Chrome 中打开它打印的一次性链接（`http://127.0.0.1:8765/bootstrap?t=…`，10 分钟内有效），选择 **Cable**（有线），然后点 **Start mirroring**（开始投屏）。在 iPad 上，实时画面和指针坐标会跟随设备旋转。

**构建 `Pane.exe`**

```powershell
pip install pyinstaller pillow
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

可执行文件生成在 `dist\Pane.exe`。

## 必读提示

- 首次连接请插线并选择 **Cable**（有线），这是最稳定的路径。
- 只有在完成 **Set up Wi-Fi**（设置 Wi-Fi）后才选择 **Wi-Fi**，届时拔掉线缆、保持手机解锁，且两台设备在同一专用网络上。
- VPN 或隔离无线客户端的路由器会让 Wi-Fi 发现不到 iPhone。USB 不使用这种发现方式。
- 在投屏画面上右键发送"主屏幕"操作。
- 从下边缘向上拖动回到主屏幕；在松手前停顿则打开 App 切换器。
- 开始前退出相机、语音备忘录或任何正在使用麦克风的 App。这类 App 在前台时 iOS 不会串流显示画面。

## 操作方式

| 在电脑上 | 在 iPhone 上 |
| --- | --- |
| 左键点击 / 拖动 | 点按 / 滑动 |
| 右键点击 | 主屏幕 |
| 键盘 | 在聚焦的输入框中打字 |
| Ctrl+C / V / X / A / Z | 复制 / 粘贴 / 剪切 / 全选 / 撤销 |
| 边框上的侧边按键 | 锁定、音量、静音 |

浮动工具栏可以放在设备下方或侧边。用它的方向按钮切换布局。打开 **More → Customize toolbar**（更多 → 自定义工具栏）可把工具拖到工具坞、移回 More，或重新排序。自定义托盘还提供键盘可用的固定工具选择器，以及 **Reset to default**（恢复默认）。Pane 会在本地分别保存工具顺序和方向。

## 工作原理

Pane 使用 [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) 打开与 Xcode 同类的隧道，可通过 USB，或配对后通过 Wi-Fi。iOS 27 或更高版本上手机以 HEVC 发送显示画面，Chrome 或 Edge 负责解码。触控、按键和键盘输入以 HID 事件形式发回。一切都监听在 `127.0.0.1` 上。

```
iPhone ── USB 或 Wi-Fi ──▶ Pane ──▶ 窗口（视频 + 输入）
```

## 常见问题

**支持 iOS 26 吗？** 没有画面。视频需要 iOS 27 起步。更早版本可以连接、可能接受输入，但不发送画面帧。

**需要越狱或 Mac 吗？** 不需要。

**不用线可以吗？** 可以。完成一次 USB 配对后，在同一 Wi-Fi 下、iPhone 解锁状态即可。

**有任何数据上传吗？** 没有。视频和输入只在 iPhone 和电脑之间传输。

**Windows SmartScreen 对 `Pane.exe` 发出警告。** 该文件尚未代码签名。选择*更多信息 → 仍要运行*，或从源码构建。

## 联系方式

请通过 [GitHub issue](https://github.com/teyboxv1/pane-iphone-mirror-windows/issues) 报告问题。遇到黑屏，请先检查 iOS 版本。

## 许可证

Copyright (C) 2026 Pane contributors。见 [COPYRIGHT.md](COPYRIGHT.md)。

Pane 是自由软件，采用 [GNU 通用公共许可证 v3.0](LICENSE)（`GPL-3.0-only`）授权。你可以使用、分享、修改、fork 和出售它。如果你分发它，必须传递同样的自由和源码。见 [COMPLIANCE.md](COMPLIANCE.md)。

`Pane.exe` 打包了采用各自许可证的第三方软件：见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)。每个 Release 都附带相应源码、许可证文本和 SBOM。

贡献：[CONTRIBUTING.md](CONTRIBUTING.md)（提交必须按 [DCO](DCO) 签署）。安全报告：[SECURITY.md](SECURITY.md)。名称和徽标：[TRADEMARKS.md](TRADEMARKS.md)。

与 Apple Inc. 无关联，也未获其背书。iPhone、iPad、iOS 和 iPadOS 是 Apple Inc. 的商标。
