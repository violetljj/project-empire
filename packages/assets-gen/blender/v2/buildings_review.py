"""Render the eight seats on each Blackwood building at the same camera and 24 px."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import imbuf
import numpy as np

sys.dont_write_bytecode = True
HERE=Path(__file__).resolve().parent
sys.path[:0] = [str(HERE),str(HERE.parent)]
from gen_portraits import draw_text, load_fonts, to_imbuf
from inspect_asset import read_geometry
from inspect_v2 import MODELS, palette
from units_review import color_visibility, composite, paint_strip


def write_card(target, rows, colors):
    width,height=794,64+42*len(rows)
    card=np.full((height,width,4),255,dtype=np.uint8)
    card[...,:3]=(29,31,32)
    title,body,mono=load_fonts()
    labels=[(title,20,22,26,(243,230,202),"Blackwood / Building ownership at 24 px")]
    for seat,color in enumerate(colors):
        x=365+seat*52
        card[42:47,x:x+22,:3]=tuple(bytes.fromhex(color[1:]))
        labels.append((mono,11,x,58,(223,213,192),f"P{seat+1}"))
    for i,(name,thumbs) in enumerate(rows):
        top=64+42*i
        card[top+40,22:width-13,:3]=(56,53,47)
        labels.append((body,15,22,top+26,(231,222,203),name.replace("v2_", "", 1)))
        for j,thumb in enumerate(thumbs):
            composite(card,thumb,361+j*52,top+3)
    buffer=to_imbuf(card)
    for label in labels:
        draw_text(buffer,*label)
    imbuf.write(buffer,filepath=str(target))
    buffer.free()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models",type=Path,default=MODELS)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--threads",type=int,default=2)
    parser.add_argument("ids",nargs="*")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    models=json.loads((args.models/"manifest.json").read_text(encoding="utf-8"))["models"]
    reports=json.loads((args.models/"reports.json").read_text(encoding="utf-8"))["assets"]
    limits={row["id"]:row["triangleLimit"] for row in reports}
    colors=palette()
    selected=[m for m in models if m["category"].startswith("building_") or m["id"]=="v2_flagpole"]
    if args.ids:
        selected=[m for m in selected if m["id"] in args.ids]
    rows,results=[],[]
    args.output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix="empire-building-review-") as temp:
        for row in selected:
            identity=row["id"]
            entry=row | {"hardLimit":limits[identity],"targetMax":limits[identity]}
            points,pieces,asset=read_geometry(args.models/f"{identity}.glb",entry)
            _,native,reference=paint_strip(points,pieces,colors,Path(temp)/"seats.png",args.threads)
            metrics=color_visibility(native,reference,colors)
            # Buildings have large neutral architecture and a small replaceable
            # pennant. Twelve screen pixels are required for units, six here.
            metrics["passed"]=min(metrics["coloredPixels"].values()) >= 6 and metrics["closestSeatDistance"] >= 9
            results.append({"id":identity,"assetPassed":asset["ok"],"seatColor24px":metrics})
            rows.append((identity,native))
            print("SEATS",identity,metrics,flush=True)
    write_card(args.output/"building-seats.png",rows,colors)
    (args.output/"building-seats.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    if not all(r["assetPassed"] and r["seatColor24px"]["passed"] for r in results):
        raise RuntimeError("One or more building colors did not read at 24 px")


if __name__=="__main__":
    main()
