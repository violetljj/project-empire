"""Build one Windows x64 EXE with the public verification key, never a player credential."""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
CLIENT = BASE / "client"
WORK = ROOT / "tmp/cnb-updates/_scratch"
REF = Path(os.environ["SystemRoot"]) / "Microsoft.NET/Framework64/v4.0.30319"
DLLS = ("mscorlib", "System", "System.Core", "System.Drawing", "System.Windows.Forms",
        "System.Runtime.Serialization", "System.Xml", "System.IO.Compression",
        "System.IO.Compression.FileSystem", "System.Net.Http")


def compile_cs(output, args):
    sdks = subprocess.check_output(["dotnet", "--list-sdks"], text=True).splitlines()
    versions = [line.split(" [") for line in sdks if " [" in line]
    if not versions:
        raise RuntimeError("A .NET SDK is required to build the Windows launcher.")
    sdk, root = versions[-1]
    csc = Path(root.rstrip("]")) / sdk / "Roslyn/bincore/csc.dll"
    subprocess.run(["dotnet", csc, "/noconfig", "/nologo", "/langversion:latest", "/deterministic+",
                    "/nostdlib+", "/optimize+", "/platform:x64", "/warnaserror+",
                    *(f"/reference:{REF / (x + '.dll')}" for x in DLLS),
                    f"/out:{output}", *args], check=True)


def build(output, public, repo, *, testing=False):
    if repo != "local" and (len(repo) > 255 or not re.fullmatch(
            r"[a-z0-9][a-z0-9._-]*(?:/[a-z0-9][a-z0-9._-]*)+", repo)):
        raise ValueError("Use group/repo/desktop (without URL, credentials or tag).")
    if output.exists() or len(public.read_bytes()) != 65:
        raise ValueError("Use a new output path and a valid publisher public key.")
    WORK.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="shell-", dir=WORK) as work:
        temp = Path(work)
        (temp / "channel.txt").write_text(repo, encoding="ascii")
        subprocess.run(["node", CLIENT / "ShellArt.mjs", temp / "hall.jpg", temp / "icon.ico",
                        temp / "sortie.png"], check=True)
        args = ["/target:exe" if testing else "/target:winexe",
                f"/win32manifest:{CLIENT / 'launcher.manifest'}", f"/win32icon:{temp / 'icon.ico'}",
                f"/resource:{public},publisher.pub",
                *(f"/resource:{temp / name},{name}" for name in ("channel.txt", "hall.jpg", "sortie.png")),
                *sorted(CLIENT.glob("*.cs"))]
        if testing:
            args.extend(["/define:TESTING", BASE / "tests/Harness.cs"])
        compile_cs(temp / "EmpireLauncher.exe", args)
        with (temp / "EmpireLauncher.exe").open("rb") as src, output.open("xb") as target:
            target.write(src.read())
    print(f"Built {output} ({repo})", flush=True)
