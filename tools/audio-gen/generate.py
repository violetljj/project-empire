"""Rebuild un-authored TASK-253 mono effects with Python 3 and FFmpeg (libvorbis).

Run python tools/audio-gen/generate.py [--ffmpeg /path/to/ffmpeg].
Tuning and variant filenames live in the client's audio manifest.
"""

import argparse
from array import array
import json
import math
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

import court_ui
import feedback
import task285_sfx

RATE = 48_000
TAU = math.tau
AUDIO = Path(__file__).resolve().parents[2] / "crates/empire-client/assets/audio"

# Each transient combines decaying, slightly inharmonic resonances with a
# band-limited noise burst. Frequencies are Hz, envelope times are seconds.
# (partials, frequency ratios, decay, noise gain, noise cutoff)
MATERIALS = {
    "hide":  ((1.0, .3, .1), (1., 1.42, 2.36), .065, .52, 1050),
    "wood":  ((.8, .4, .2), (1., 2.47, 3.86), .036, .63, 2500),
    "stone": ((.55, .4, .25), (1., 1.73, 2.8), .027, .72, 4750),
    "iron":  ((.7, .38, .24), (1., 2.71, 4.13), .082, .43, 6000),
    "bell":  ((.6, .36, .16), (1., 2.03, 2.76), .133, .09, 3800),
    "cloth": ((.08, .02), (1., 1.6), .105, 1.7, 1700),
    "snap":  ((.28, .14), (1., 2.5), .012, 1.2, 3600),
}

# Events use distinct material, cadence and spectral range. Pitch/spacing/gain
# also vary within each recipe to give adjacent variants different transients.
# Each tuple describes a start time, material, fundamental frequency and gain.
RECIPES = {
    **feedback.IMPACTS,
    "unit.hit": (.30, [(0, "hide", 142, .9), (.013, "iron", 741, .44)]),
    "unit.death": (.58, [(0, "cloth", 142, .50), (.12, "hide", 77, .95), (.22, "stone", 263, .40)]),
    "formation.charge": (.76, [(0, "cloth", 223, .65), (.15, "wood", 187, .42),
                                (.26, "hide", 126, .7), (.35, "wood", 164, .63), (.41, "hide", 103, .9)]),
    "formation.charge_blocked": (.56, [(0, "hide", 91, .9), (.025, "iron", 531, .6),
                                        (.10, "wood", 221, .54), (.19, "iron", 354, .24)]),
    "building.complete": (.55, [(0, "wood", 232, .75), (.135, "wood", 316, .55), (.16, "iron", 907, .23)]),
    "building.destroyed": (.94, [(0, "wood", 169, .68), (.04, "stone", 97, .62), (.16, "hide", 61, .95),
                                  (.24, "wood", 113, .55), (.35, "stone", 332, .49), (.53, "stone", 457, .23)]),
    "work.woodcut": (1.63, [(0.16, "cloth", 208, .29), (.33, "wood", 270, .85),
                            (.78, "cloth", 181, .34), (.97, "wood", 232, .95), (1.04, "snap", 547, .32)]),
    "work.mine": (1.88, [(.16, "iron", 765, .64), (.18, "stone", 372, .75),
                         (.92, "iron", 628, .83), (.94, "stone", 354, .64), (1.09, "stone", 564, .38)]),
    "work.farm": (2.14, [(.09, "cloth", 97, .84), (.28, "cloth", 81, .65), (.40, "hide", 103, .27),
                         (1.17, "cloth", 106, .76), (1.28, "wood", 101, .32)]),
    "work.slaughter": (1.72, [(.14, "cloth", 231, .52), (.31, "hide", 155, .86),
                              (.34, "wood", 183, .50), (.91, "cloth", 212, .44), (1.09, "hide", 141, .70)]),
    "age.up": (.64, [(0, "iron", 612, .39), (.082, "bell", 932, .81)]),
    "alert.under_attack": (.67, [(0, "bell", 800, .88), (.215, "bell", 820, .97)]),
    "treaty.proposed": (.50, [(0, "cloth", 180, .68), (.12, "wood", 425, .67)]),
    "treaty.completed": (.52, [(0, "wood", 394, .6), (.14, "wood", 578, .61), (.15, "bell", 945, .22)]),
    "match.victory": (.69, [(0, "hide", 163, .39), (.08, "bell", 694, .75)]),
    "match.defeat": (.69, [(0, "iron", 292, .48), (.12, "hide", 103, .82)]),
    "ui.click": (.079, [(0, "snap", 887, .77), (.009, "wood", 415, .19)]),
}

# Independent, additive layers. The light layer is distant skirmishing,
# medium adds jostling wood/armour and heavy adds rolling low impacts.
BEDS = {
    "battle.light": (4.9, 10, [("iron", 740), ("stone", 422), ("cloth", 163)]),
    "battle.medium": (5.7, 19, [("wood", 196), ("iron", 405), ("stone", 255)]),
    "battle.heavy": (6.1, 28, [("hide", 91), ("wood", 117), ("cloth", 105)]),
}


def strike(samples, rng, position, material, frequency, gain, wrap):
    amplitudes, ratios, decay, noise_gain, cutoff = MATERIALS[material]
    frequency *= rng.uniform(.91, 1.09)
    decay *= rng.uniform(.82, 1.18)
    gain *= rng.uniform(.87, 1.13)
    phases = [rng.uniform(0, TAU) for _ in ratios]
    pitch_steps = [TAU * frequency * ratio / RATE for ratio in ratios]
    # Difference of two low-pass filters suppresses DC and harsh white hiss.
    upper = 1 - math.exp(-TAU * cutoff / RATE)
    lower = 1 - math.exp(-TAU * cutoff * .18 / RATE)
    slow = fast = 0.0
    start = round(position * RATE)
    length = round(6 * decay * RATE)
    if not wrap:
        length = min(length, len(samples) - start)
    for i in range(length):
        t = i / RATE
        white = rng.uniform(-1., 1.)
        fast += upper * (white - fast)
        slow += lower * (white - slow)
        resonances = sum(a * math.sin(p + i * step) for a, p, step in zip(amplitudes, phases, pitch_steps))
        attack = min(1., t / (.024 if material == "cloth" else .002))
        envelope = attack * math.exp(-t / decay)
        value = gain * envelope * (resonances + noise_gain * 3 * (fast - slow))
        samples[(start + i) % len(samples)] += value


def synthesize(event, seed):
    rng = random.Random(seed)
    bed = event in BEDS
    if bed:
        duration, count, sources = BEDS[event]
        pattern = []
        for _ in range(count):
            material, frequency = rng.choice(sources)
            pattern.append((rng.uniform(0, duration), material, frequency, rng.uniform(.25, .7)))
    else:
        duration, pattern = RECIPES[event]
    samples = array("d", [0.0]) * round(duration * RATE)
    tempo = 1.0 if bed else rng.uniform(.95, 1.05)
    for position, material, frequency, gain in pattern:
        strike(samples, rng, position * tempo, material, frequency, gain, bed)
    feedback.friction(samples, event, rng, RATE)
    if not bed:
        fade = round(.01 * RATE)
        for i in range(fade):
            samples[-1 - i] *= i / fade
    peak = max(map(abs, samples))
    # Leave headroom for Vorbis reconstruction. Mixer gain lives in manifest.
    pcm = array("h", (round(sample * (22_000 / peak)) for sample in samples))
    if sys.byteorder == "big":
        pcm.byteswap()
    return pcm.tobytes()


def encode(ffmpeg, pcm, dest, seed, gain_db=0.):
    gain = ["-af", f"volume={gain_db:.6f}dB"] if gain_db else []
    subprocess.run([
        ffmpeg, "-nostdin", "-y", "-loglevel", "error",
        "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "pipe:0", *gain,
        "-c:a", "libvorbis", "-q:a", "4", "-flags:a", "+bitexact",
        "-fflags", "+bitexact", "-serial_offset", str(seed & 0x7fff_ffff), str(dest),
    ], input=pcm, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg executable with libvorbis")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--feedback-only", action="store_true", help="Rebuild only the nine selection/order/UI cues")
    mode.add_argument("--high-frequency-only", action="store_true", help="Rebuild the twelve production events from TASK-285")
    mode.add_argument("--court-only", action="store_true", help="Rebuild only the lobby and HUD gestures")
    args = parser.parse_args()
    manifest = json.loads((AUDIO / "manifest.json").read_text(encoding="utf-8"))
    events = manifest["events"]
    if args.feedback_only:
        selected = feedback.EVENTS
    elif args.high_frequency_only:
        selected = task285_sfx.DURATION
    elif args.court_only:
        selected = court_ui.BALANCE_DB
    else:
        selected = (*task285_sfx.DURATION, *court_ui.BALANCE_DB)
        # Write legacy effects first: the encoded unit.hit pair supplies the
        # energy reference for both full and incremental feedback runs.
        for event, spec in events.items():
            # Leave recorded speech and hand-edited field recordings intact.
            if event in selected or spec["category"] == "speech" or spec.get("authored"):
                continue
            for filename in spec["variants"]:
                seed = zlib.crc32(filename.encode("utf-8"))
                pcm = synthesize(event, seed)
                dest = AUDIO / filename
                dest.parent.mkdir(exist_ok=True, parents=True)
                encode(args.ffmpeg, pcm, dest, seed)

    # The named subsets also contain hand-edited releases. They must obey
    # the same ownership flag as the full legacy pass above.
    selected = [event for event in selected if not events[event].get("authored")]
    if not selected:
        return
    hit = events["unit.hit"]
    hit_db = feedback.reference_energy(args.ffmpeg, AUDIO, hit["variants"])
    hit_gain = manifest["buses"][hit["bus"]] * hit["volume"]
    with TemporaryDirectory(dir=AUDIO) as temporary:
        draft = Path(temporary) / "draft.ogg"
        for event in selected:
            spec = events[event]
            score = court_ui.score if event in court_ui.BALANCE_DB else task285_sfx.score
            if event in feedback.EVENTS or event in court_ui.BALANCE_DB:
                gain = manifest["buses"][spec["bus"]] * spec["volume"]
                target = hit_db - 3 + 20*math.log10(hit_gain/gain) + court_ui.BALANCE_DB.get(event, 0.)
            else:
                target = task285_sfx.NOTICE_LUFS[event]
            for variant, filename in enumerate(spec["variants"], start=1):
                dest = AUDIO / filename
                dest.parent.mkdir(exist_ok=True, parents=True)
                seed = zlib.crc32(filename.encode("utf-8"))
                pcm = score(event, variant, seed)
                encode(args.ffmpeg, pcm, draft, seed)
                correction = target-feedback.measure(args.ffmpeg, draft)
                encode(args.ffmpeg, pcm, draft, seed, correction)
                actual = feedback.measure(args.ffmpeg, draft)
                if abs(target-actual) > .15:
                    raise ValueError(f"{filename}: measured {actual:.3f} LUFS, expected {target:.3f}")
                draft.replace(dest)


if __name__ == "__main__":
    main()
