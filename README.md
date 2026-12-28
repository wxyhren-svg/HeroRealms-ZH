# 英雄领域 · Hero Realms 简体中文补丁

**[下载 1227b 安装包](https://github.com/wxyhren-svg/HeroRealms-ZH/releases/download/1227b/HeroRealms-ZH-1227b-Steam27471145.zip)**　·　[安装与还原](使用说明.md)　·　[反馈翻译问题](https://github.com/wxyhren-svg/HeroRealms-ZH/issues)

面向 Windows Steam 版的非官方汉化。打开牌局，可以直接用中文读市场里的卡名、卡牌效果和回合提示。点开「死亡之触」，还可以查看行动类型与献祭效果。

![战士对牧师的实机牌局，市场中可见招募、征税和死亡之触](screenshots/zh-play.jpg)

![死亡之触的卡牌正文与关键词](screenshots/card.jpg)

## 第一次安装

仅适配 **Steam Build 27471145**（20261217.1.1 c127r395）。需要正版游戏和 Python 3.10 或更高版本。请从上方下载带版本号的 ZIP，GitHub 自动生成的 Source code 不含差分数据。

1. 在 Steam 库中右击游戏，选择「管理 → 浏览本地文件」，复制包含 `hr.exe` 的目录路径，然后退出游戏。
2. 解压下载包，保留里面的 `.deltas.zip` 文件。在 `patch.py` 所在文件夹打开 PowerShell。
3. 修改第一行路径，逐行执行。检查通过后再安装，完成后从 Steam 启动。

```powershell
$game = "D:\steam\steamapps\common\Hero Realms"
python -B -X utf8 .\patch.py check "$game"
python -B -X utf8 .\patch.py install "$game"
```

**恢复英文**时退出游戏，在同一窗口运行下方命令。如果重新打开了 PowerShell，请先重新设置 `$game`。

```powershell
python -B -X utf8 .\patch.py restore "$game"
```

安装器会核对输入与输出文件的 SHA-256，写入前备份到 `%LOCALAPPDATA%\HeroRealmsZhPatch`。遇到版本不匹配请停止安装。Steam 更新后请等待对应版本的补丁。

## 当前进度

战士对牧师 AI 实测完成了加载、出牌、购买「死亡之触」和「征税」、结束回合及 AI 行动，随后进入玩家第 3 回合。战役、联网和其他职业尚未逐项验证。截图里仍可见 Guard、UNDO，部分悬浮提示和新闻也保留英文。

如遇头像转圈或加载停滞，请记录游戏版本、进度数字和对阵职业。补丁不改动下载缓存。反馈漏译时请附卡牌名称、所在界面和截图，遮挡账号信息。

## 开发与许可

- `patch.py` 通过 Windows MSDelta 应用双向差分，涉及 66 个语言资源和一个游戏程序集，另生成一个中文显示辅助 DLL。
- `ui/` 包含显示辅助程序的 C# 源码和词表。只修改源码不会改变已发布的安装包。
- `build_package.py` 保留了 1227b 的制包和隔离测试流程。它依赖开发目录中的原版备份、清单与汉化构建产物，单独克隆仓库无法重建发行包。
- 原创工具代码采用 [MIT 许可](LICENSE)。游戏、商标、截图中的美术及其他第三方内容归各自权利人所有，不在代码授权范围内。项目与官方无隶属关系。

安装包 SHA-256 为 `ea7d68974a1c289b2a70b7dc0ed6a0d3570ccd7706f6010c58e7dff113632ccc`。
