"""Rebuild the 16 production sound families in the desktop audio manifest.

python packages/assets-gen/audio/generate_sfx.py [--ffmpeg PATH] [--event unit.hit]

Default scope excludes all TASK-285 effects and music. Use --include-task285
to explicitly rebuild both generations. Do not run the legacy generate.py
without --high-frequency-only; its old placeholder writer follows live paths.
"""
import argparse
from array import array
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import zlib

ROOT = Path(__file__).resolve().parents[3]
AUDIO = ROOT / "crates/empire-client/assets/audio"
LEGACY = ROOT / "tools/audio-gen"
sys.path.insert(0, str(LEGACY))
import feedback
from generate import encode

import foley_events
import foley_loops


def levels(ffmpeg, path):
    """Whole-program loudness and reconstructed peak of the encoded file."""
    result = subprocess.run(
        [ffmpeg, "-nostdin", "-nostats", "-hide_banner", "-i", str(path),
         "-af", "ebur128=peak=true", "-f", "null", "-"], check=True, capture_output=True, text=True)
    summary = result.stderr.rsplit("Summary:", 1)[-1]
    match = re.search(r"\bI:\s+(-?[\d.]+) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary)
    if not match or not peak:
        raise ValueError(f"No loudness/true peak for {path}: {summary}")
    return float(match[1]), float(peak[1])


def soften_contacts(pcm, gain):
    """Keep brief contact peaks in headroom without ducking a work/bed loop."""
    samples = array("h", pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    scale = 10**(gain/20) / 32768
    knee, ceiling = .34, .55
    for i, raw in enumerate(samples):
        level = abs(raw)*scale
        if level > knee:
            shaped = knee + (ceiling-knee)*math.tanh((level-knee)/(ceiling-knee))
            samples[i] = round(math.copysign(shaped/scale, raw))
    if sys.byteorder == "big":
        samples.byteswap()
    return samples.tobytes()


def rebuild(ffmpeg, events, dest, staging):
    specs = json.loads((AUDIO/"manifest.json").read_text(encoding="utf-8"))["events"]
    completed = []
    for event in events:
        spec = specs[event]
        loop = event in foley_loops.LOOPS
        names = [f"sfx/{event.replace('.', '_')}_{n}.ogg" for n in (1, 2)]
        if spec["variants"] != names or spec["loop"] != loop:
            raise ValueError(f"Live paths or loop contract changed for {event}: {spec}")
        if loop:
            _, level = foley_loops.LOOPS[event]
            targets = (level, level)
            renderer = foley_loops.render
        else:
            _, targets = foley_events.SHOTS[event]
            renderer = foley_events.render
        for variant, (name, target) in enumerate(zip(names, targets)):
            seed = zlib.crc32(name.encode("utf-8"))
            draft = staging/Path(name).name
            pcm = renderer(event, variant, seed)
            encode(ffmpeg, pcm, draft, seed)
            initial = levels(ffmpeg, draft)[0] if loop else feedback.measure(ffmpeg, draft)
            gain = target - initial
            encode(ffmpeg, pcm, draft, seed, gain)
            whole, peak = levels(ffmpeg, draft)
            if peak > -1.0:
                pcm = soften_contacts(pcm, gain)
                encode(ffmpeg, pcm, draft, seed, gain)
                whole, peak = levels(ffmpeg, draft)
            actual = whole if loop else feedback.measure(ffmpeg, draft)
            # One extra compensation can be needed when encoding changes the
            # gating decision or the attack energy across a Vorbis band edge.
            if abs(target - actual) > .14:
                encode(ffmpeg, pcm, draft, seed, gain + target - actual)
                whole, peak = levels(ffmpeg, draft)
                actual = whole if loop else feedback.measure(ffmpeg, draft)
            if abs(target - actual) > .15 or peak > -1.0:
                raise ValueError(f"{name}: {actual:.3f} LUFS (target {target}), {peak:.1f} dBTP")
            completed.append((draft, dest/name))
            print(f"{name}: {actual:.2f} LUFS ({'whole loop' if loop else 'first 400ms'})", flush=True)
    # Do not publish a partially rendered/uncalibrated batch on encoder failure.
    (dest/"sfx").mkdir(parents=True, exist_ok=True)
    for draft, output in completed:
        draft.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg with libvorbis and ebur128")
    parser.add_argument("--output", type=Path, default=AUDIO, help="Audio root; useful for comparing a clean rebuild")
    scope = parser.add_mutually_exclusive_group()
    events = (*foley_events.SHOTS, *foley_loops.LOOPS)
    scope.add_argument("--event", choices=events, action="append", help="Render just this pair (repeatable)")
    scope.add_argument("--include-task285", action="store_true", help="Also rebuild the previous 12 signed families")
    args = parser.parse_args()
    if args.include_task285 and args.output.resolve() != AUDIO:
        parser.error("--include-task285 uses the live desktop audio root")
    temp = ROOT / "tmp/task-286/sfx"
    temp.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=temp) as holder:
        rebuild(args.ffmpeg, list(dict.fromkeys(args.event or events)), args.output, Path(holder))
    if args.include_task285:
        subprocess.run([sys.executable, "-B", str(LEGACY/"generate.py"),
                        "--high-frequency-only", "--ffmpeg", args.ffmpeg], check=True)


if __name__ == "__main__":
    main()
