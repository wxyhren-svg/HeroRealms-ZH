# 在 Windows x64 上打包安装器

使用 Python 3.11 和 PyInstaller 6.22.3。解压 [1227c 脚本版](https://github.com/wxyhren-svg/HeroRealms-ZH/releases/tag/1227c) 后，仅将内部的 `HeroRealms-27471145-1227c.deltas.zip` 放到当前仓库根目录。保留仓库中的新版 `patch.py`。

```powershell
python -m PyInstaller --onefile --windowed --noupx --name HeroRealms-ZH-1227c-Setup --add-data "HeroRealms-27471145-1227c.deltas.zip;." installer.py
```

输出位于 `dist`。使用 `--check-only` 可在不显示窗口的情况下检查本机游戏版本，不写入游戏目录。返回码 0 表示检测完成，详情见 `%LOCALAPPDATA%\HeroRealmsZhPatch\installer.log`。
