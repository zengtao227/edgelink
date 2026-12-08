<p align="center">
  <img src="./assets/readme/hero.zh-CN.svg" width="100%" alt="EdgeLink：把 Mac 指针推过屏幕边缘，直接在旁边的安卓手机上继续操作">
</p>

<p align="center"><a href="README.md">English</a> · <b>简体中文</b> · <a href="README.de.md">Deutsch</a></p>

把 Android 手机放在 Mac 旁边，把指针推过屏幕边缘，它就变成 Android 自己的指针继续移动，Mac 的键盘和剪贴板也跟着过去。把指针推到手机屏幕的另一侧边缘，就回到 Mac。不投屏，手机上也不需要安装任何应用。

EdgeLink 基于 [DualGlide](https://github.com/faddies/dualglide) 修改，区别之一是不会在手机上打开未加密的 Wi-Fi 端口。在 Samsung Galaxy S25 Edge（Android 17）和 macOS 上开发和测试。

## 能用到手机上的东西

- **指针。** 手机上显示的是 Android 自己的指针；可以滚动，滚动速度可调。
- **键盘。** 用 Mac 键盘在手机上打字。Command 键在手机上当作 Ctrl，所以 ⌘C / ⌘V 可以复制粘贴。
- **剪贴板（文字），双向。** 在 Mac 上复制，移到手机上粘贴；反过来也行。
- **文件。** 把文件拖到手机所在的边缘，就会发到手机的 `Download/EdgeLink` 文件夹。
- **位置。** 手机可以放在 Mac 的任意一侧，也可以只占边缘的一段（上半段、中间、下半段……），就像在"显示器"设置里摆放 iPad 一样。

| 快捷键 | 作用 |
| --- | --- |
| <kbd>Ctrl</kbd> <kbd>Opt</kbd> <kbd>Cmd</kbd> <kbd>B</kbd> | 跳到手机，或回到 Mac |
| <kbd>Ctrl</kbd> <kbd>Opt</kbd> <kbd>Cmd</kbd> <kbd>S</kbd> | 把 Finder 里选中的文件发到手机 |
| <kbd>Ctrl</kbd> <kbd>Opt</kbd> <kbd>Cmd</kbd> <kbd>G</kbd> | 把手机"下载"文件夹里最新的文件取到 `~/Downloads/FromPhone` |

## 工作方式

<p align="center">
  <img src="./assets/readme/how-it-works.zh-CN.svg" width="100%" alt="Mac 上的 EdgeLink 菜单栏程序通过 adb 连接手机上的 scrcpy 服务端；鼠标和键盘以虚拟 USB 设备的形式传给手机，剪贴板文字和文件可以双向传">
</p>

Mac 上的菜单栏程序负责盯着指针。指针越过边缘后，EdgeLink 启用手机上 scrcpy 的小型服务端（不传画面和声音），把鼠标和键盘作为虚拟 USB 设备发过去，手机会把它们当成真实的硬件。插着 USB 线时走 USB，否则走已配对的无线调试（TLS 加密）。连接断开后会自动重连。

## 快速开始

1. Mac 上：安装 [Homebrew](https://brew.sh)，然后运行 `brew install scrcpy`。还需要 adb（platform-tools）37 或更新版本。EdgeLink 按 scrcpy 5.0.1 编写；scrcpy 升级后，它每次启动都会检查手机是否还接受它的虚拟鼠标，不兼容时会提醒你更新。
2. 手机上：打开开发者选项里的 USB 调试和/或无线调试。无线调试需要配对一次：`adb pair <ip:端口> <配对码>`。
3. **三星手机：** Auto Blocker 会同时拦截 USB 调试和无线调试。要把它关掉，**并且**关掉它下面的"自动打开（Turn on automatically）"选项，否则 30 分钟后它会自己重新打开，切断连接。
4. 运行一次 `Install EdgeLink.command`。菜单栏会出现一个鼠标图标；按提示打开**辅助功能**权限（测试中不需要"输入监控"），然后选择 **Start**。

`Test Phone Pointer.command` 只会让手机上的指针画几个方块，不需要任何 Mac 权限，可以单独用来检查手机连接。

## 相对 DualGlide 的改动

基于 DualGlide（MIT 许可，上游提交 `eb1f4b5`；原版说明见 [`README.upstream.md`](README.upstream.md)）。

- **不再开放未加密的 Wi-Fi 端口。** DualGlide 会把手机切换到老式的 `adb tcpip 5555`，这个端口不加密，而且在任何网络上都一直开着，直到手机重启。EdgeLink 插着 USB 线时走 USB（最流畅），否则只用已配对的无线调试（TLS 加密）。在 Android 17 上，无线调试连到你没有允许过的网络时会自动关闭，所以手机只在你家的 Wi-Fi 上可被连接。
- **不接 DeX 也能正确使用手机屏幕。** 使用手机本身的屏幕尺寸（DualGlide 默认按 1000×562 的横屏计算），竖着用的手机上，返回边缘和进入位置都是对的。
- **手机在边缘上的位置**可以在菜单里设置。
- **断线后自动重连。**
- **从内置硬盘上的副本运行**（`~/Library/Application Support/EdgeLink`），源代码文件夹可以放在外接硬盘上。在这个仓库里每次 git 提交、合并或切换分支后，都会自动重新安装这份副本（`.githooks`，由安装程序启用）；只有程序外壳真的变了才会重建，所以 macOS 权限不会丢失。
- 剪贴板（文字）同步默认开启，可以在菜单里关闭。
- **English、简体中文、Deutsch：** 菜单、通知和安装提示自动跟随 macOS 的语言，也可以在菜单的"语言"里切换。

## 安全说明

指针在手机上时，EdgeLink 会把你在 Mac 上敲的键转发给手机；它需要辅助功能权限来监听鼠标和键盘。除了通过 adb 发给手机，它不会把任何数据发往别处。安装前请先读一读代码（只有两个 Python 文件）。

## 卸载

退出 EdgeLink，删除 `~/Applications/EdgeLink.app`、`~/Library/Application Support/EdgeLink`、`~/.edgelink-ui.json`、`~/.edgelink.lock`，以及（如果开启过开机自启）`~/Library/LaunchAgents/com.zengtao.edgelink.plist`，再在辅助功能里移除 EdgeLink。

## 许可证

MIT，见 [`LICENSE`](LICENSE)（保留了 DualGlide 原作者的版权声明）。
