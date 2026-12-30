"""Windows installer for the 1227c release. No network access required."""
import contextlib
import ctypes
import io
import os
from pathlib import Path
import queue
import re
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import winreg

import patch

HOME = Path(os.environ["LOCALAPPDATA"]) / "HeroRealmsZhPatch"
PAYLOAD = Path(__file__).with_name("HeroRealms-27471145-1227c.deltas.zip")
SHA256 = "0aaea414e416735efd409edf92c00d8ace90f3f3736341104a86acb5117f4092"
STATES = {
    "en": ("Steam 英文原版", "安装中文"),
    "previous": ("1227b 中文版，可直接升级", "升级到 1227c"),
    "zh": ("已安装 1227c 中文版，无需重复安装", None),
    "mixed": ("上次安装未完成，可继续安装或恢复英文", "继续安装"),
}


def locate():
    roots = []
    for hive, key, field in [
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Valve\Steam", "InstallPath"),
    ]:
        try:
            with winreg.OpenKey(hive, key) as handle:
                roots.append(Path(winreg.QueryValueEx(handle, field)[0]))
        except OSError:
            pass
    roots.append(Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Steam")
    libraries = list(roots)
    for root in set(roots):
        try:
            text = (root / "steamapps/libraryfolders.vdf").read_text(encoding="utf-8-sig")
            libraries.extend(Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', text))
        except (OSError, UnicodeError):
            continue
    for library in dict.fromkeys(libraries):
        apps = library / "steamapps"
        try:
            manifest = (apps / "appmanifest_1569700.acf").read_text(encoding="utf-8-sig")
            folder = re.search(r'"installdir"\s+"([^"\\/]+)"', manifest)
            game = apps / "common" / (folder[1] if folder else "Hero Realms")
            if (game / "hr.exe").is_file():
                return game
        except (OSError, UnicodeError):
            continue
    return None


def execute(action, game):
    if not (game / "hr.exe").is_file():
        raise ValueError("未找到 hr.exe，请选择 Steam 游戏目录。")
    if patch.file_hash(PAYLOAD) != SHA256:
        raise ValueError("补丁数据不完整，请从项目发布页重新下载。")
    if action in ("install", "restore"):
        patch.run(action, game)
    return patch.run("check", game)


def main():
    ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    probe = sys.argv[1:] == ["--check-only"]
    if probe:
        root.withdraw()
    root.title("英雄领域  ·  简体中文补丁")
    root.resizable(False, False)
    root.configure(bg="#f3f5f7")
    root.option_add("*Font", "{Microsoft YaHei UI} 10")
    header = tk.Frame(root, bg="#17273c", padx=24, pady=16)
    header.pack(fill="x")
    tk.Label(header, text="英雄领域   /   Hero Realms", font=("Microsoft YaHei UI", 16, "bold"),
             bg="#17273c", fg="white").pack(anchor="w")
    tk.Label(header, text="非官方简体中文补丁  1227c     ·     Steam Build 27471145",
             bg="#17273c", fg="#d7e3ef").pack(anchor="w")
    panel = tk.Frame(root, bg="#f3f5f7", padx=24, pady=18)
    panel.pack(fill="both")
    path = tk.StringVar()
    ttk.Label(panel, text="游戏目录", background="#f3f5f7").pack(anchor="w")
    row = ttk.Frame(panel)
    row.pack(fill="x", pady=(6, 14))
    ttk.Entry(row, textvariable=path, state="readonly", width=53).pack(side="left", fill="x", expand=True)
    select = ttk.Button(row, text="浏览…")
    select.pack(side="right")
    status = tk.Label(panel, text="", font=("Microsoft YaHei UI", 11, "bold"), bg="#f3f5f7")
    status.pack(anchor="w")
    note = tk.Label(panel, justify="left", bg="#f3f5f7", fg="#38495d", wraplength=490)
    note.pack(anchor="w", pady=(4, 10))
    bar = ttk.Progressbar(panel, mode="indeterminate")
    bar.pack(fill="x")
    actions = tk.Frame(panel, bg="#f3f5f7")
    actions.pack(fill="x", pady=(16, 0))
    primary = tk.Button(actions, text="安装中文", bg="#096758", fg="white", disabledforeground="#c2d5cf",
                        relief="flat", padx=18, pady=6)
    primary.pack(side="right")
    restore = ttk.Button(actions, text="恢复英文")
    restore.pack(side="right", padx=10)
    check = ttk.Button(actions, text="重新检测")
    check.pack(side="left")
    events = queue.Queue()
    busy = False
    result = 1

    def worker(action, target):
        log = io.StringIO()
        error = ""
        state = None
        try:
            HOME.mkdir(parents=True, exist_ok=True)
            with contextlib.redirect_stdout(log):
                state = execute(action, target)
        except Exception as exc:
            error = str(exc) or type(exc).__name__
        try:
            with (HOME / "installer.log").open("a", encoding="utf8") as out:
                print(time.strftime("%Y-%m-%d %H:%M:%S"), action, target, log.getvalue(), error, file=out)
        except OSError:
            pass
        events.put((state, error, action))

    def finish():
        nonlocal busy, result
        try:
            state, error, action = events.get_nowait()
        except queue.Empty:
            root.after(100, finish)
            return
        busy = False
        bar.stop()
        select.configure(state="normal")
        check.configure(state="normal")
        if state:
            title, button = STATES[state]
            status.configure(text=title, fg="#096758")
            primary.configure(text=button or "已是最新版", state="normal" if button else "disabled")
            restore.configure(state="disabled" if state == "en" else "normal")
            tip = "请退出游戏后操作。安装前会自动备份原文件。"
            if state == "zh":
                tip = "可以从 Steam 启动游戏。需要卸载补丁时，请先退出游戏，再点「恢复英文」。"
            elif action == "restore":
                tip = "已恢复英文，可以从 Steam 启动游戏。"
            note.configure(text=tip)
            result = 0
        else:
            status.configure(text="检测或操作未完成", fg="#a33525")
            note.configure(text=error)
        if probe:
            root.destroy()

    def start(action):
        nonlocal busy
        if busy:
            return
        if not path.get():
            found = locate()
            if found:
                path.set(str(found))
            else:
                status.configure(text="未自动找到游戏", fg="#a33525")
                note.configure(text="点「浏览」，选择包含 hr.exe 的 Hero Realms 文件夹。")
                primary.configure(state="disabled")
                restore.configure(state="disabled")
                if probe:
                    root.after(10, root.destroy)
                return
        if action == "restore" and not messagebox.askyesno("恢复英文", "卸载此目录中的汉化补丁并恢复英文？\n" + path.get()):
            return
        busy = True
        for widget in (select, check, primary, restore):
            widget.configure(state="disabled")
        status.configure(text={"install": "正在安装中文…", "restore": "正在恢复英文…",
                               "check": "正在核对游戏版本…"}[action], fg="#17273c")
        note.configure(text="请勿关闭窗口或启动游戏。")
        bar.start()
        threading.Thread(target=worker, args=(action, Path(path.get())), daemon=True).start()
        root.after(100, finish)

    def browse():
        folder = filedialog.askdirectory(title="选择包含 hr.exe 的文件夹", mustexist=True)
        if folder:
            path.set(folder)
            start("check")

    select.configure(command=browse)
    check.configure(command=lambda: start("check"))
    primary.configure(command=lambda: start("install"))
    restore.configure(command=lambda: start("restore"))
    root.protocol("WM_DELETE_WINDOW", lambda: None if busy else root.destroy())
    start("check")
    root.mainloop()
    return result if probe else 0


if __name__ == "__main__":
    sys.exit(main())

