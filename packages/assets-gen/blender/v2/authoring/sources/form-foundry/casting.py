"""Single-ticket production: python -B casting.py Crucible [Match ...]"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import ledger

here = ledger.here

sys.dont_write_bytecode = True
sys.path.insert(1, str(here.parent / "form-frontier"))
from commission import blender, env, root, uv


def scratch(job):
    return root / "tmp" / job.here.name / "_scratch"


def forge(tag, steps, job=ledger):
    concepts = job.concepts
    stage = scratch(job) / tag
    stage.mkdir(exist_ok=True, parents=True)
    assert (concepts / (tag + ".svg")).is_file()
    batch = steps.split(",")
    if "verify" in batch and tag in job.review:
        batch.insert(batch.index("verify"), "audit")
    for cmd in batch:
        start = time.perf_counter()
        tool = [str(job.here / job.driver), tag, str(stage), cmd]
        if cmd in ("model", "proof", "bake") or (cmd == "audit" and job.kits[tag][2] != "Arbalest"):
            call = [
                blender,
                "-b",
                "--factory-startup",
                "-t",
                "3",
                "--python-exit-code",
                "1",
                "-P",
                tool[0],
                "--",
                *tool[1:],
            ]
        elif cmd in ("atlas", "verify", "rank", "audit"):
            call = uv + tool
        else:
            raise ValueError(cmd)
        subprocess.run(call, env=env, cwd=root, check=True)
        print(tag, cmd, round(time.perf_counter() - start, 1), flush=True)


def issue(tag, job=ledger):
    out = job.out
    asset = job.uid(tag)
    stage = scratch(job) / tag / "issued"
    files = [f"desktop/{asset}.glb", f"sources/form-guard/reference/{asset}.json"]
    files += [f"desktop/vat/{asset}/{p}" for p in ("positions.png", "normals.png", "vat.json")]
    report = json.loads((out / (tag + "Audit.json")).read_bytes())
    assert all((out / (tag + ext)).is_file() for ext in ["Front.png", ".blend", "Strip.jpg"])
    assert report["id"] == asset and report["passVat"]
    assert all(
        hashlib.sha256((stage / key).read_bytes()).hexdigest() == report["digests"][key] for key in files
    )
    for key in files:
        file = here.parents[1] / key
        file.parent.mkdir(exist_ok=True, parents=True)
        if file.exists() and hashlib.sha256(file.read_bytes()).hexdigest() == report["digests"][key]:
            continue
        # Replace modified content only. A running viewer may map the last revision read-only.
        tmp = file.with_name(file.name + ".issuing")
        if tmp.exists():
            raise RuntimeError(f"unfinished write at {tmp}")
        shutil.copyfile(stage / key, tmp)
        tmp.replace(file)
        assert hashlib.sha256(file.read_bytes()).hexdigest() == report["digests"][key]
    print("issued", asset, flush=True)


def submit(job=ledger):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tags", nargs="+", choices=job.kits)
    p.add_argument("--steps", default="model,proof,atlas,bake,rank,verify")
    p.add_argument("--inside", action="store_true")
    args = p.parse_args()
    if args.steps == "issue":
        for k in args.tags:
            issue(k, job)
    elif args.inside:
        errors = []
        for k in args.tags:
            try:
                forge(k, args.steps, job)
            except subprocess.CalledProcessError as exc:
                print("REVIEW", k, exc, flush=True)
                errors.append(k)
        if errors:
            raise SystemExit("Check these cuts: " + ", ".join(errors))
    else:
        for j in range(0, len(args.tags), 4):
            tags = args.tags[j : j + 4]
            subprocess.run(
                [
                    "node",
                    "tools/job-lock/cli.mjs",
                    "run",
                    "--resource",
                    "light",
                    "--threads",
                    "3",
                    "--output",
                    str(scratch(job)),
                    "--name",
                    job.out.name.lower() + "-" + "-".join(tags),
                    "--",
                    sys.executable,
                    "-B",
                    str(Path(sys.argv[0]).resolve()),
                    *tags,
                    "--steps",
                    args.steps,
                    "--inside",
                ],
                cwd=root,
                env=env,
                check=True,
            )


if __name__ == "__main__":
    submit()
