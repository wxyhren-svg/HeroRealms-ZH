"""Build and test bidirectional MSDelta data against the known original and 1227c."""

from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

from patch import Delta, digest, file_hash, patch_game, safe_path


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
BUILD = "27471145"
CANDIDATE = "candidate-20261227-204031-034887-a62bbedeb7eb"
STEAM = Path(r"D:\steam\steamapps\common\Hero Realms")
PAYLOAD = HERE / f"HeroRealms-{BUILD}-1227c.deltas.zip"
ANCHORS = ("hr.exe", "hr_Data/StreamingAssets/aa/catalog.bin")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def split_for_delta(source, target):
    # Bound input sizes for MSDelta. Match a small unchanged span to follow file offsets.
    limit = 8 * 1024 * 1024
    if max(len(source), len(target)) <= limit:
        yield 0, source, target
        return
    target_size = limit * 3 // 4
    difference = 0
    for position in range(0, len(target), target_size):
        block = target[position:position + target_size]
        for offset in range(4096, min(256 * 1024, len(block) - 96), 4096):
            anchor = block[offset:offset + 96]
            if len(set(anchor)) < 12:
                continue
            hit = source.find(anchor)
            if hit >= 0:
                difference = hit - position - offset
                break
        start = max(0, min(position + difference - (limit - target_size) // 2,
                           len(source) - limit))
        yield start, source[start:start + limit], block


def build():
    original = load(PROJECT / "trial-origin.json")["files"]
    candidate = PROJECT / "releases" / CANDIDATE
    candidate_files = load(candidate / "manifest.json")["files"]
    diagnostics = PROJECT / "diagnostics" / "live-1227"
    backup = diagnostics / ("steam-" + CANDIDATE) / "data"
    live_ui = HERE
    dll_hashes = {n:file_hash(HERE/n) for n in ("UI-local.dll","HeroRealmsZhView.dll")}
    files = []
    if len(original) != 419 or len(candidate_files) != 66:
        raise ValueError("unexpected baseline or candidate")
    for name, entry in sorted(candidate_files.items()):
        relative = f"hr_Data/{name}"
        if entry["source"] != original[relative]:
            raise ValueError(f"baseline mismatch {relative}")
        target = HERE/name if name=="resources.assets" else candidate/"data"/name
        files.append((relative,backup/name,target,entry["source"],file_hash(target) if name=="resources.assets" else entry["after"]))
    dll = "hr_Data/Managed/herorealms.scripts.dll"
    files.append((dll, diagnostics / "original.dll", live_ui / "UI-local.dll",
                  original[dll], dll_hashes["UI-local.dll"]))
    helper = "HeroRealmsZhView.dll"
    files.append((f"hr_Data/Managed/{helper}", None, live_ui / helper,
                  None, dll_hashes[helper]))
    for idx in (1,3):
        name = f"hr_Data/sharedassets{idx}.assets.resS"
        target = HERE/Path(name).name
        files.append((name,STEAM/name,target,original[name],file_hash(target)))
    manifest = {
        "format": "hero-realms-msdelta-1", "build": BUILD, "localization": "1227c",
        "anchors": {path: original[path] for path in ANCHORS}, "files": [],
    }
    with ZipFile(PROJECT/"patch-msdelta/HeroRealms-27471145-1227b.deltas.zip") as old:
        prior={x["path"]:x["after"] for x in json.loads(old.read("manifest.json"))["files"]}
    delta = Delta()
    staging = PAYLOAD.with_suffix(".building")
    with ZipFile(staging, "w", compression=ZIP_DEFLATED) as archive:
        for index, (name, clean, localized, before, after) in enumerate(files, 1):
            source = clean.read_bytes() if clean else b""
            target = localized.read_bytes()
            if (digest(source) if clean else None) != before or digest(target) != after:
                raise ValueError(f"source or target hash mismatch {name}")
            if file_hash(safe_path(STEAM, name)) != prior.get(name,before):
                raise ValueError(f"installed baseline does not match {name}")
            entry = {"path": name, "before": before, "after": after}
            directions = [(source, target, "forward")]
            if clean:
                directions.append((target, source, "reverse"))
            if prior.get(name,before) not in (before,after):
                previous = (STEAM/name).read_bytes()
                entry["previous"] = prior[name]
                directions.append((previous,target,"upgrade"))
                if clean:
                    directions.append((previous,source,"downgrade"))
            for base, result, direction in directions:
                entry[direction] = []
                for part, (offset, base_block, result_block) in enumerate(split_for_delta(base, result)):
                    address = f"{direction}/{index:02d}-{part}.delta"
                    try:
                        patch = delta.create(base_block, result_block)
                    except OSError as error:
                        raise ValueError(f"delta creation failed {name} {address}") from error
                    if delta.apply(base_block, patch) != result_block:
                        raise ValueError(f"delta round trip failed {name} {address}")
                    archive.writestr(address, patch)
                    entry[direction].append({"delta": address, "offset": offset, "size": len(base_block)})
            manifest["files"].append(entry)
        archive.writestr("manifest.json", json.dumps(manifest, indent=2))
    os.replace(staging, PAYLOAD)
    return files, manifest


def verify(files, manifest):
    work = Path(tempfile.mkdtemp(prefix="hr-1227c-")).resolve()
    game = work / "Hero Realms"
    backups = work / "backup"
    backups.mkdir()
    for name, source, _, _, _ in files:
        path = safe_path(game, name)
        path.parent.mkdir(exist_ok=True, parents=True)
        if source:
            path.write_bytes(source.read_bytes())
    for name, expected in manifest["anchors"].items():
        path = safe_path(game, name)
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(safe_path(STEAM, name).read_bytes())
        assert file_hash(path) == expected
    sentinel = game / "fixture-unmodified.txt"
    sentinel.write_bytes(b"unrelated file")

    def hashes():
        return {name: file_hash(safe_path(game, name)) for name, *_ in files}

    def invoke(action, success=True):
        result = subprocess.run([sys.executable, "-X", "utf8", str(HERE / "patch.py"),
                                 action, str(game)], env={**os.environ, "LOCALAPPDATA": str(backups)},
                                capture_output=True, encoding="utf-8", errors="replace")
        print(result.stdout + result.stderr, end="", flush=True)
        assert (result.returncode == 0) == success, action

    clean = {name: before for name, _, _, before, _ in files}
    localized = {name: after for name, _, _, _, after in files}
    assert hashes() == clean
    invoke("check")
    invoke("install")
    assert hashes() == localized
    invoke("check")
    invoke("install")
    assert hashes() == localized
    invoke("restore")
    assert hashes() == clean
    invoke("restore")
    path = safe_path(game, files[0][0])
    original = path.read_bytes()
    path.write_bytes(original + b"fixture mismatch")
    changed = hashes()
    invoke("install", success=False)
    assert hashes() == changed
    path.write_bytes(original)
    entry = manifest["files"][0]
    path.write_bytes(files[0][2].read_bytes())
    invoke("check")
    invoke("install")
    assert hashes() == localized
    invoke("restore")
    assert hashes() == clean
    for name,*_ in files:
        safe_path(game,name).write_bytes((STEAM/name).read_bytes())
    invoke("check")
    invoke("install")
    assert hashes()==localized
    invoke("restore")
    assert hashes()==clean
    assert sentinel.read_bytes() == b"unrelated file"
    with ZipFile(PAYLOAD) as archive:
        patch_game("check", STEAM, archive, None)
    print("PASS: install, duplicate install, restore, duplicate restore, altered-file rejection, "
          "mixed-state reinstall and restore, unmodified sentinel, and 1227b upgrade and restore.")
    print(f"Fixture: {work}")


if __name__ == "__main__":
    verify(*build())
