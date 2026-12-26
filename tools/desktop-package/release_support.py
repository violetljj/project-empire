"""Portable build identity, offline troubleshooting, and file-by-file provenance."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from sources import ALLOCATOR_NOTICE, source_index

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS.parent / "qa-desktop"))
from provenance import checkout, identity, sources, sha

CHECKER = "support/check.cjs"
LIST = "support/inventory.json"
VERSION = "support/version.json"
README = "快速开始.txt"
CHECK = "检查安装.cmd"
COMPAT = "兼容启动.cmd"
SUPPORT = {README, CHECK, COMPAT, CHECKER, LIST, VERSION}
BOOT = {"ui/fonts/empire-serif.woff2", "assets/texture-formats.json",
        "assets/audio/manifest.json", "assets/audio/music/cues.json"}
RECORD = "tools/desktop-package/release_support.py"


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf8")


def origin(root):
    revision, _ = checkout(root)
    state = identity({"commit": revision}, "portable", {}, root)
    if not revision or len(revision) != 40 or state["dirty"] is None:
        raise ValueError("Could not establish the build checkout")
    return {"revision": revision, "dirty": state["dirty"], "dirtyFiles": state["dirtyFiles"]}


def start(root, build, version, bc, *, png=False):
    # Never include machine paths, Git remotes, environment values or player data in a public file.
    summary = sources(build)
    initial = {
        **origin(build), "sourceSha256": summary["sourceSha256"], "sourceFiles": summary["sourceFiles"],
        "assetCheckout": origin(root), "version": version,
        "profile": "bc7" if bc else "png" if png else "universal", "target": "windows-x86_64",
    }
    return {"build": str(build), "root": str(root), "summary": initial}


def checker():
    return """@echo off
setlocal
chcp 65001 >nul
set "NODE_OPTIONS="
set "NODE_PATH="
if not exist "%~dp0relay\\node.exe" (
  echo 随包运行时缺失。请把原版 ZIP 完整解压到新目录。
  pause
  exit /b 1
)
"%~dp0relay\\node.exe" "%~dp0support\\check.cjs"
set "result=%ERRORLEVEL%"
pause
exit /b %result%
"""


def compatible():
    return """@echo off
setlocal
chcp 65001 >nul
set "WGPU_BACKEND=dx12"
set "WGPU_DX12_COMPILER=fxc"
set "EMPIRE_GRAPHICS=low"
set "EMPIRE_AUDIO=0"
echo 兼容启动：DX12、低画质、关闭声音。仅本次有效。
start "" /D "%~dp0" "%~dp0empire-client.exe"
"""


def quickstart(meta, records, *, allocator=False):
    label = {
        "universal": "通用版，保留 PNG 回退。显卡能力不确定或要跨机使用时选此版。",
        "bc7": "BC7 专版，要求显卡支持 BC7。其他设备请用通用版；兼容启动不会补回贴图。",
        "png": "PNG 专版，供不支持 BC7 的设备使用。支持 BC7 的设备请选 BC7 版，"
               "不要为节省下载量误选 PNG 版：它可能增加载入时间和显存用量。跨机或不确定时请选通用版。",
    }[meta["profile"]]
    status = "含本地变更" if meta["dirty"] else "源工作树干净"
    notice = f"显存分配器许可见 {ALLOCATOR_NOTICE}。\n" if allocator else ""
    return f"""代号：帝国    {meta["version"]}  ·  Windows x64 便携版
{label}
构建 {meta["revision"][:12]}（{status}）  /  程序 {meta["executableSha256"][:12]}

开始第一局
1. 把整个 ZIP 解压到新目录，保留所有子目录。不要在压缩包内直接运行。
2. 双击 empire-client.exe。需要 Microsoft Edge WebView2 Runtime 和可用的显卡驱动。
3. 第一次可选新手引导；时间不多，可选风磨渡的守渡、护商或反攻。
4. 单机 Esc 打开菜单，F1 看快捷键与术语，F5 快速存档，F8 快速读档。
   重设过的按键以游戏内说明为准。联机不提供存读档，房主离开会结束全局。

游玩记录留在本机
在资源管理器地址栏输入 %APPDATA%\\ProjectEmpire 。saves 目录放存档，
player-settings.json 和 graphics.txt 保存个人设置。读档前的回退点仅在本局有效。
升级先退出游戏，备份整个个人目录，再把新版完整解压到另一个目录。
不要覆盖旧包。旧档可迁移时按新规则续局；不兼容请用旧版打开副本。
这是便携 ZIP，不注册卸载程序。退出后移走游戏目录，不要误删个人目录或备份。

打不开、画面异常或没有声音
· 先运行“检查安装.cmd”。检查只读安装文件，不删除存档，不联网，不代替来源鉴别。
· 缺件或损坏：核实可用空间，把同一版本重新解压到新目录。
· 没有界面：检查 WebView2 Runtime 和个人目录写入权限，修复后重启。
· 黑屏：更新显卡驱动，试“兼容启动.cmd”。它只为本次选择 DX12、低画质和静音。
· P07：当前设备不支持专版所需的 BC7 贴图。请改用通用版，解压到新目录。
· 没有声音：先从主程序正常启动，检查系统输出设备和游戏中的总音量、各分轨静音。
· 无法保存：检查个人目录可用空间与权限。不要用新档覆盖仅有的备份。
· 可从 Esc → 设置 → 本局诊断 查看摘要。部分启动故障另记入个人目录
  diagnostics\\latest.txt。分享前请自行检查，不要附邀请码、地址或整个存档目录。

文件记录
support\\version.json 记录构建与运行文件指纹；support\\inventory.json 记录逐件来源。
record/source 为仓库相对路径；relay/ 开头的是随包材料，git:blob: 是历史对象。
仅有运行材料 {records.get("runtime_only",0)} 项；材料不完整 {records.get("incomplete",0)} 项；
未映射 {records.get("unmapped",0)} 项。来源线索不等于发行许可或权属结论。
随包依赖说明见 relay\\THIRD-PARTY-NOTICES.txt、relay\\NODE-LICENSE.txt。
{notice}大厅题字为 Noto Serif SC 子集，字体信息和许可文本见 ui\\fonts\\NotoSerifSC-OFL.txt。
"""


def stamp(path):
    item = path.stat()
    return item.st_size, item.st_mtime_ns


def index_payload(files, references):
    if set(files) != set(references):
        raise ValueError("Missing provenance rows")
    index, timestamps = {}, {}
    for name, path in sorted(files.items()):
        before = stamp(path)
        fingerprint = sha(path)
        if before != stamp(path) or before[0] <= 0:
            raise ValueError(f"Changed or empty while recording provenance: {name}")
        index[name] = {"bytes": before[0], "sha256": fingerprint, **references[name]}
        timestamps[name] = before
    return index, timestamps


def emit(scratch, inputs, metadata, references):
    """Two-level digest: version identifies inventory, inventory covers every other member."""
    if SUPPORT.intersection(inputs):
        raise ValueError("Duplicate support path")
    files = dict(inputs)
    references = dict(references)
    meta = dict(metadata, schema=1, executableSha256=sha(files["empire-client.exe"]))
    counts = Counter(row["status"] for row in references.values())
    (scratch / "support").mkdir(exist_ok=True)
    guide = quickstart(meta, counts, allocator=ALLOCATOR_NOTICE in files)
    for name, data in ((CHECK, checker()), (COMPAT, compatible()), (README, guide)):
        path = scratch / name
        path.write_text(data, encoding="utf-8-sig" if name==README else "utf-8", newline="\r\n")
        files[name] = path
        references[name] = {"source": RECORD, "status": "build_record", "record": RECORD}
    files[CHECKER] = SCRIPTS / "check.cjs"
    references[CHECKER] = {"source":"tools/desktop-package/check.cjs","status":"source_record","record":RECORD}
    index, stamps = index_payload(files, references)
    if index["empire-client.exe"]["sha256"] != meta["executableSha256"]:
        raise ValueError("Executable changed after build")
    statuses = dict(Counter(row["status"] for row in index.values()))
    data = encode({"schema":1,"counts":statuses,"items":index,
                   "excludes":[LIST, VERSION], "generator":RECORD, "licenseClearance":"not_assessed"})
    meta.update(payloadSha256=hashlib.sha256(data).hexdigest(), files=len(index),
                startup={k:v["bytes"] for k,v in index.items() if k in BOOT or k.startswith("hud/")})
    for name, raw in ((LIST,data),(VERSION,encode(meta))):
        files[name] = scratch/name
        files[name].write_bytes(raw)
        stamps[name] = stamp(files[name])
    print(f"[desktop-package] {len(index)} SHA-256 records; inventory {meta['payloadSha256'][:12]} · {statuses}",
          flush=True)
    return files, stamps


def finish(scratch, files):
    params = json.loads((scratch / "origin.json").read_bytes())
    build, root, meta = Path(params["build"]), Path(params["root"]), params["summary"]
    current = sources(build)
    if current["sourceSha256"] != meta["sourceSha256"]:
        raise ValueError("Build inputs changed during compilation. Rebuild from the intended version.")
    return emit(scratch, files, meta, source_index(root, files))
