"""Offline prints only, never a write into the game's music folder.

music-python -B tools/audio-gen/standards/press.py --out tmp/score-pass byzantine_med
Each module supplies both the waiting and fighting versions of its own theme.
"""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zlib

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from ink9 import Bank
from silk9 import render
from studio import FFMPEG
from struck import add_resonance

sys.path.append(str(Path(__file__).resolve().parents[1]))
from music import RATE, encode, eos, levels, seam, stream_info

CIVS = ("byzantine_med", "ironforge_guild", "nordic_viking",
        "desert_oasis", "meso_sun", "east_asia")
PROBE = FFMPEG.with_name("ffprobe.exe")
PATCH_BANK = {key: folder for key, (_, folder) in Bank().patches.items()}


def print_cue(root, style, state):
    song = importlib.import_module(style).arrange(state == "battle")
    name = f"{style}.{state}.1"
    frames = round(song.end * RATE * 60 / song.tempo[0][1])
    assert len(song.tempo) == 1 and 60 * RATE <= frames <= 110 * RATE
    print(name, song.title, frames, flush=True)
    bus, info, *_ = render(song)
    add_resonance(bus, song, info)
    used = {PATCH_BANK[part.cfg["patch"]] for part in song.parts.values()}
    if info["warnings"] or used - {"Orch8", "Orient8"}:
        raise ValueError(f"{name}: check notes and sample credits: {used}, {info['warnings']}")
    # No fade between repetitions. Release, room and counterline all
    # ring out over the opening pick-up of the next traversal.
    extra = bus[frames:]
    signal = bus[:frames].copy()
    signal[:len(extra)] += extra
    assert signal.shape == (frames, 2) and np.isfinite(signal).all()
    dest = root / style / (state + "_1.ogg")
    dest.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root) as work:
        raw = Path(work) / "master.f32"
        seed = zlib.crc32(name.encode())
        signal.astype("<f4", copy=False).tofile(raw)
        loud, peak = levels(FFMPEG, raw, True)
        gain = -18 - loud
        if peak + gain > -2.0:
            # Sample-local soft knee keeps the shape at the loop point.
            signal *= 10**(gain/20)
            m = np.abs(signal)
            high = m > .48
            signal[high] = np.sign(signal[high]) * (.48 + .26 * np.tanh((m[high]-.48) / .26))
            signal.astype("<f4", copy=False).tofile(raw)
            gain = -18 - levels(FFMPEG, raw, True)[0]
        for _ in range(2):
            encode(FFMPEG, raw, dest, gain, seed)
            loud, peak = levels(FFMPEG, dest)
            if abs(loud+18) <= .15:
                break
            gain += -18 - loud
    assert eos(dest) == frames
    assert abs(loud+18) <= .30 and peak <= -1.2, (name, loud, peak)
    evidence = dict(title=song.title, id=name, loopEndSample=frames, lufs=loud,
                    peak=peak, seam=seam(FFMPEG, dest, frames),
                    sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),
                    stream=stream_info(PROBE, dest), players=info["players"],
                    banks={key: info["indices"][key] for key in sorted(used)}, warnings=info["warnings"])
    print(loud, peak, evidence["seam"], info["warnings"][:6], flush=True)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("civ", nargs="+", choices=CIVS)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--state", choices=("tension", "battle"))
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    tracks = []
    for style in dict.fromkeys(args.civ):
        for state in ([args.state] if args.state else ["tension", "battle"]):
            tracks.append(print_cue(args.out, style, state))
            (args.out / "prints.json").write_text(json.dumps(tracks, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
