"""Install or reverse the pinned Hero Realms localization on Windows."""

import argparse
import csv
import ctypes as c
import hashlib
import json
import msvcrt
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
from zipfile import ZipFile


class DeltaInput(c.Structure):
    _fields_ = [("data", c.c_void_p), ("size", c.c_size_t), ("editable", c.c_int)]


class DeltaOutput(c.Structure):
    _fields_ = [("data", c.c_void_p), ("size", c.c_size_t)]


class Delta:
    def __init__(self):
        system = Path(os.environ["SystemRoot"]) / "System32" / "msdelta.dll"
        self.lib = c.WinDLL(str(system), use_last_error=True)
        self.lib.ApplyDeltaB.argtypes = [c.c_int64, DeltaInput, DeltaInput, c.POINTER(DeltaOutput)]
        self.lib.CreateDeltaB.argtypes = [
            c.c_int64, c.c_int64, c.c_int64, *[DeltaInput] * 5, c.c_void_p,
            c.c_uint32, c.POINTER(DeltaOutput),
        ]
        self.lib.DeltaFree.argtypes = [c.c_void_p]

    @staticmethod
    def call(function, *args):
        buffers = []
        inputs = []
        for arg in args:
            if isinstance(arg, bytes):
                buffer = c.c_char_p(arg)
                buffers.append(buffer)
                arg = DeltaInput(c.cast(buffer, c.c_void_p), len(arg), 0)
            inputs.append(arg)
        return function(*inputs)

    def convert(self, function, *args):
        result = DeltaOutput()
        if not self.call(function, *args, c.byref(result)):
            raise c.WinError(c.get_last_error())
        try:
            return c.string_at(result.data, result.size)
        finally:
            self.lib.DeltaFree(result.data)

    def create(self, source, target):
        # DELTA_FILE_TYPE_RAW preserves the exact byte stream for Unity assets and PE files.
        return self.convert(self.lib.CreateDeltaB, 1, 0, 0, source, target,
                            b"", b"", b"", None, 0)

    def apply(self, source, patch):
        return self.convert(self.lib.ApplyDeltaB, 0, source, patch)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    if not path.exists():
        return None
    with path.open("rb") as file:
        hasher = hashlib.sha256()
        for block in iter(lambda: file.read(1024 * 1024), b""):
            hasher.update(block)
        return hasher.hexdigest()


def safe_path(root, name):
    parts = PurePosixPath(name).parts
    if not parts or parts[0] not in ("hr.exe", "hr_Data"):
        raise ValueError(f"不支持的路径 {name}")
    if any(part in ("..", ".") or "\\" in part or ":" in part for part in parts):
        raise ValueError(f"不支持的路径 {name}")
    path = root.joinpath(*parts)
    if path.resolve() != path:
        raise ValueError(f"路径含链接或重定向 {name}")
    return path


def running_game():
    tasklist = Path(os.environ["SystemRoot"]) / "System32" / "tasklist.exe"
    info = subprocess.check_output(
        [str(tasklist), "/FI", "IMAGENAME eq hr.exe", "/FO", "CSV", "/NH"],
        text=True, errors="replace", creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return any(row and row[0].lower() == "hr.exe" for row in csv.reader(info.splitlines()))


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".hr-zh-", delete=False) as file:
        temporary = Path(file.name)
        try:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
            file.close()
            os.replace(temporary, path)
        finally:
            file.close()
            temporary.unlink(missing_ok=True)


def patch_game(action, root, archive, backups):
    manifest = json.loads(archive.read("manifest.json"))
    if manifest.get("localization") != "1227c" or manifest["format"] != "hero-realms-msdelta-1" or manifest["build"] != "27471145":
        raise ValueError("补丁清单格式不匹配")
    for name, expected in manifest["anchors"].items():
        if file_hash(safe_path(root, name)) != expected:
            raise ValueError(f"仅支持 Steam Build 27471145，版本校验失败 {name}")

    plan = []
    observed = set()
    matches_previous = True
    for entry in manifest["files"]:
        path = safe_path(root, entry["path"])
        if not path.parent.is_dir():
            raise ValueError(f"游戏目录不完整 {entry['path']}")
        current = file_hash(path)
        prior = entry.get("previous", entry["before"] if entry["path"].endswith(".resS") else entry["after"])
        matches_previous &= current == prior
        if current == entry["before"]:
            observed.add("en")
        elif "previous" in entry and current == entry["previous"]:
            observed.add("previous")
        elif current == entry["after"]:
            observed.add("zh")
        else:
            raise ValueError(f"文件版本不匹配 {entry['path']}")
        expected = entry["before" if action == "restore" else "after"]
        if current != expected:
            plan.append((entry, path, current, expected))

    if action == "check":
        state = "previous" if matches_previous else (
            "en" if observed == {"en"} else "zh" if observed == {"zh"} else "mixed")
        print({"previous": "1227b 中文版，可直接升级", "en": "Steam 英文原版",
               "zh": "1227c 中文版", "mixed": "部分已安装，可重新安装或回退"}[state])
        return state
    if not plan:
        print("已处于所请求的版本。")
        return
    if running_game():
        raise ValueError("请先正常退出 Hero Realms")

    transaction = Path(tempfile.mkdtemp(prefix=f"{action}-", dir=backups))
    delta = Delta()
    for index, (entry, path, current, expected) in enumerate(plan):
        if file_hash(path) != current:
            raise ValueError(f"准备期间文件发生变化 {entry['path']}")
        original = path.read_bytes() if current else b""
        if current and digest(original) != current:
            raise ValueError(f"备份校验失败 {entry['path']}")
        (transaction / f"{index}.before").write_bytes(original)
        if expected is None:
            continue
        mode = "reverse" if action == "restore" else "forward"
        if "previous" in entry and current == entry["previous"]:
            mode = "downgrade" if action == "restore" else "upgrade"
        output = b"".join(
            delta.apply(original[part["offset"]:part["offset"] + part["size"]],
                        archive.read(part["delta"]))
            for part in entry[mode]
        )
        if digest(output) != expected:
            raise ValueError(f"差分输出校验失败 {entry['path']}")
        (transaction / f"{index}.after").write_bytes(output)

    journal = [{"path": entry["path"], "before": current, "after": expected}
               for entry, _, current, expected in plan]
    atomic_write(transaction / "journal.json", json.dumps(
        {"root": str(root), "action": action, "files": journal},
        indent=2, ensure_ascii=False).encode("utf-8"))
    print(f"备份目录 {transaction}", flush=True)
    completed = []
    try:
        if running_game():
            raise ValueError("游戏已启动，请退出后重试")
        for index, (_, path, current, expected) in enumerate(plan):
            if file_hash(path) != current:
                raise ValueError(f"写入前文件发生变化 {path.name}")
            if expected is None:
                path.unlink()
            else:
                data = (transaction / f"{index}.after").read_bytes()
                if digest(data) != expected:
                    raise ValueError(f"暂存文件校验失败 {path.name}")
                atomic_write(path, data)
            completed.append(index)
            if file_hash(path) != expected:
                raise ValueError(f"写入后文件校验失败 {path.name}")
    except BaseException:
        for index in reversed(completed):
            _, path, current, expected = plan[index]
            if file_hash(path) != expected:
                raise ValueError(f"回退时发现文件变化，保留备份 {transaction}")
            if current is None:
                path.unlink()
            else:
                data = (transaction / f"{index}.before").read_bytes()
                if digest(data) != current:
                    raise ValueError(f"回退备份校验失败 {path.name}")
                atomic_write(path, data)
        raise
    for index in range(len(plan)):
        (transaction / f"{index}.after").unlink(missing_ok=True)
    print(f"{'已恢复英文' if action == 'restore' else '已安装 1227c 中文'}，核验 {len(plan)} 项变更。")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check", "install", "restore"))
    parser.add_argument("game", type=Path, help="游戏根目录，即 hr.exe 所在目录")
    args = parser.parse_args()
    run(args.action, args.game)


def run(action, game):
    root = game.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("请选择游戏根目录")
    package = Path(__file__).with_name("HeroRealms-27471145-1227c.deltas.zip")
    with ZipFile(package) as archive:
        if action == "check":
            return patch_game(action, root, archive, None)
        location = Path(os.environ["LOCALAPPDATA"]) / "HeroRealmsZhPatch"
        backups = location / digest(os.path.normcase(str(root)).encode())[:20]
        backups.mkdir(parents=True, exist_ok=True)
        with (backups / "patch.lock").open("a+b") as lock:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            patch_game(action, root, archive, backups)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        print(f"补丁未完成。{error}", file=sys.stderr)
        sys.exit(1)
