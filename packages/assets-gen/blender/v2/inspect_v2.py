"""Run the shared asset-inspection renderer against the standalone v2 manifest."""

from argparse import ArgumentParser
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from inspect_asset import inspect_asset

ROOT = Path(__file__).resolve().parents[4]
MODELS = ROOT / "packages/client/public/assets/models/v2"


def palette():
    text = (ROOT / "packages/contracts/src/primitives.ts").read_text(encoding="utf-8")
    start = text.index("export const TEAM_COLORS")
    colors = re.findall(r"'(#[0-9a-fA-F]{6})'",text[start:text.index("] as const",start)])
    if len(colors) != 8:
        raise ValueError("The project palette needs eight seat colors")
    return colors


def main():
    ap=ArgumentParser(description=__doc__)
    ap.add_argument("--models",type=Path,default=MODELS)
    ap.add_argument("--output",type=Path,default=Path(__file__).with_name("previews"))
    ap.add_argument("ids",nargs="*")
    args=ap.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    args.output.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((args.models/"manifest.json").read_text(encoding="utf-8"))
    reports=json.loads((args.models/"reports.json").read_text(encoding="utf-8"))["assets"]
    models={entry["id"]:entry for entry in manifest["models"]}
    colors=palette()
    selected=[row for row in reports if not args.ids or row["id"] in args.ids]
    if args.ids and {row["id"] for row in selected} != set(args.ids):
        ap.error("Some supplied IDs have no v2 report")
    report_path = args.output/"inspection.json"
    previous = {}
    if args.ids and report_path.is_file():
        previous = {row["id"]:row for row in json.loads(report_path.read_text(encoding="utf-8"))}
    inspection=[]
    with tempfile.TemporaryDirectory(prefix="empire-v2-inspection-") as temp:
        for info in selected:
            name=info["id"]
            preview_only=info.get("reviewOnly",False)
            source=(args.models/"review" if preview_only else args.models)/f"{name}.glb"
            standalone={"category":"infantry","footprintTiles":[2.2,.43],"expectsTeamColor":True,
                        "expectedAnimations":[], "scale":1.0}
            entry=(standalone if preview_only else models[name]) | {
                "id":name,"hardLimit":info["triangleLimit"],"targetMax":info["triangleLimit"],"advisoryBudget":True,
                "teamMaterial":"MAT_TEAM_COLOR","teamColors":colors[:2],
            }
            card=Path(temp)/f"inspect_{name}.png"
            report=inspect_asset(source,card,entry)
            shutil.copyfile(card,args.output/card.name)
            inspection.append(report)
            print("INSPECT",name,report["ok"],flush=True)
    previous.update({row["id"]:row for row in inspection})
    report_path.write_text(json.dumps(list(previous.values()),indent=2)+"\n",encoding="utf-8")
    if any(not item["ok"] for item in inspection):
        raise RuntimeError("At least one v2 contract card failed")


if __name__=="__main__":
    main()
