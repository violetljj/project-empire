"""Review the mounted limb repair and bare wild horses using the actual VAT files."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from regiment_review import render_poses, sample_poses, write_grid


KNIGHT = "v2_knight_steppe_nomad"
HORSE = "v2_wild_horse"


def card(destination, title, subtitle, targets, note):
    with TemporaryDirectory(prefix=".horse-card-", dir=destination.parent) as folder:
        scratch = Path(folder)
        poses, captions = [], []
        for root, identity, clip, fraction, label in targets:
            sample, _ = sample_poses(root / (identity + ".glb"), clip, (fraction,), scratch, root / "vat" / identity)
            poses.extend(sample)
            captions.append(f"{label}  {sample[0][0]:.3f} s")
        pixels = render_poses(poses, scratch)
    write_grid(destination, pixels, title, subtitle, captions, note)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--repair", type=Path)
    parser.add_argument("--wild", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("cards", nargs="+", choices=("repair", "herd", "motion"))
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    args.output.mkdir(parents=True, exist_ok=True)
    for name in args.cards:
        if name == "repair":
            targets = [(root, KNIGHT, clip, .57, f"{clip} · {phase}")
                       for clip in ("run", "charge") for root, phase in ((args.before, "修前"), (args.repair, "修后"))]
            card(args.output / "steppe-knight.png", "苍穹重骑 · 小腿轮廓修复", "RUN / CHARGE    30 Hz", targets,
                 "修前和修后用同一相机、同一比例和同一动作时刻。画面来自实际 VAT。")
        elif name == "herd":
            targets = [(args.wild, identity, "idle", .17, label)
                       for identity, label in ((HORSE, "浅沙骝"), (HORSE + "_chestnut", "栗棕"), (HORSE + "_gray", "烟灰"))]
            card(args.output / "wild-horse-coats.png", "草海野马 · 三种毛色", "WILD HORSE    30 Hz", targets,
                 "三个毛色沿用同一裸马骨架。鬃尾轮廓来自同一网格。")
        else:
            targets = [(args.wild, HORSE, clip, fraction, clip)
                       for clip, fraction in (("idle", .25), ("walk", .28), ("run", .91), ("death", 1.))]
            card(args.output / "wild-horse-motion.png", "草海野马 · 四个动作", "VAT    30 Hz", targets,
                 "从位置与法线贴图解码。前3个动作循环播放，倒地动作单次播放。")


if __name__ == "__main__":
    main()
