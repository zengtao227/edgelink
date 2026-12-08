# EdgeLink

[English](README.md) | **简体中文** | [Deutsch](README.de.md)

把 Mac 的鼠标和键盘直接用到放在旁边的 Android 手机上：把指针推过屏幕边缘，它就以 Android 自己的鼠标指针出现在手机上；往回推就回到 Mac。不投屏，手机上也不需要安装任何应用。

EdgeLink 基于 [DualGlide](https://github.com/faddies/dualglide) 修改（MIT 许可，上游提交 `eb1f4b5`；原版说明见 `README.upstream.md`）。在 Samsung Galaxy S25 Edge（Android 17）和 macOS 上开发和测试。

## 相对 DualGlide 的改动

- **不再开放未加密的 Wi-Fi 端口。** DualGlide 会把手机切换到老式的 `adb tcpip 5555`，这个端口不加密，而且在任何网络上都一直开着，直到手机重启。EdgeLink 插着 USB 线时走 USB（最流畅），否则只用已配对的**无线调试**（TLS 加密）。在 Android 17 上，无线调试连到你没有允许过的网络时会自动关闭，所以手机只在你家的 Wi-Fi 上可被连接。
- **不接 DeX 也能正确使用手机屏幕。** 使用手机本身的屏幕尺寸（DualGlide 默认按 1000×562 的横屏计算），竖着用的手机上，返回边缘和进入位置都是对的。
- **设置手机在屏幕边缘的位置。** 菜单里可以把手机放在 Mac 边缘的某一段（上半段、中间、下半段……），就像在"显示器"设置里摆放 iPad 一样。
- **断线后自动重连。**
- **从内置硬盘上的副本运行**（`~/Library/Application Support/EdgeLink`），源代码文件夹可以放在外接硬盘上。在这个仓库里每次 git 提交、合并或切换分支后，都会自动重新安装这份副本（`.githooks`，由安装程序启用）；只有程序外壳真的变了才会重建，所以 macOS 权限不会丢失。
- 剪贴板（文字）同步默认开启，可以在菜单里关闭。
- **English、简体中文、Deutsch：** 菜单、通知和安装提示自动跟随 macOS 的语言，也可以在菜单的“语言”里切换。

## 需要的环境

- macOS 和 Homebrew，`brew install scrcpy`（EdgeLink 会在手机上启动 scrcpy 的服务端；按 scrcpy 5.0.1 编写。scrcpy 升级后，EdgeLink 每次启动都会检查手机是否接受了它的虚拟鼠标，不兼容时会提醒你需要更新），adb（platform-tools）37 或更新版本。
- 手机上：开发者选项里打开 USB 调试和/或无线调试（无线调试需要配对一次：`adb pair <ip:端口> <配对码>`）。
- **三星手机：** Auto Blocker 会同时拦截 USB 调试和无线调试。要把它关掉，**并且**关掉它下面的"自动打开（Turn on automatically）"选项，否则 30 分钟后它会自己重新打开，切断连接。
- macOS 权限：给 EdgeLink 打开**辅助功能**（测试中不需要"输入监控"）。

## 安装

运行一次 `Install EdgeLink.command`。菜单栏会出现一个鼠标图标；按提示打开辅助功能权限，然后选择 Start。`Test Phone Pointer.command` 只会让手机上的指针画几个方块，不需要任何 Mac 权限。

## 卸载

退出 EdgeLink，删除 `~/Applications/EdgeLink.app`、`~/Library/Application Support/EdgeLink`、`~/.edgelink-ui.json`、`~/.edgelink.lock`，以及（如果开启过开机自启）`~/Library/LaunchAgents/com.zengtao.edgelink.plist`，再在辅助功能里移除 EdgeLink。

## 安全说明

指针在手机上时，EdgeLink 会把你在 Mac 上敲的键转发给手机；它需要辅助功能权限来监听鼠标和键盘。除了通过 adb 发给手机，它不会把任何数据发往别处。安装前请先读一读代码（只有两个 Python 文件）。

## 许可证

MIT，见 `LICENSE`（保留了 DualGlide 原作者的版权声明）。
