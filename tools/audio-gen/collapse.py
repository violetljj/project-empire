"""Building foley for the native battlefield (48 kHz, one spatial mono source).

Run with Python + NumPy/SciPy and FFmpeg. --sources contains <id>/source.wav
or <id>/source.mp3, the exact downloads identified by URL and digest in the
adjacent field-sources.json (CC0). No network, no master files in the runtime.
Takes share a visual timeline, not a resampled mix: break, roof, walls, scatter.
"""

import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
import zlib

import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SFX = ROOT / "crates/empire-client/assets/audio/sfx"
CATALOG = json.loads((HERE / "field-sources.json").read_text(encoding="utf8"))["recordings"]
RATE = 48_000


def samples(seconds):
    return round(seconds * RATE)


def band(x, low, high):
    return signal.sosfilt(signal.butter(2, [low, high], "bandpass", fs=RATE, output="sos"), x)


def taper(x, attack, release):
    for y, t in [(x, attack), (x[::-1], release)]:
        n = min(len(x), samples(t))
        y[:n] *= np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    return x


class Take:
    def __init__(self, duration, read, seed):
        self.mix = np.zeros(samples(duration))
        self.read = read
        self.rng = np.random.default_rng(seed)
        self.masonry = False

    def add(self, at, x, gain):
        dest = self.mix[samples(at):samples(at) + len(x)]
        dest += x[:len(dest)] * (gain / max(1e-8, np.abs(x).max()))

    def cut(self, at, key, src, length, rate, gain, low=65, high=12500, edge=(.003, .045)):
        data = self.read(key)[samples(src):samples(src + length)]
        x = np.interp(np.arange(0, len(data) - 1, rate), np.arange(len(data)), data)
        x = band(x, low, high)
        if self.masonry and key == "j1022":
            # Remove the small pebble's hollow midrange; keep the weight
            # and the bright edge so a wall doesn't sound like loose change.
            x = signal.sosfilt(signal.butter(2, [320, 2400], "bandstop", fs=RATE, output="sos"), x)
            if at < .58:
                gain *= .78
        self.add(at, taper(x, *edge), gain)

    def weight(self, at, duration, pitch, gain, attack=.025):
        # Irregular resonating mass rather than a drum hit. Broad, descending
        # secondary modes keep the fall legible on small speakers.
        t = np.arange(samples(duration)) / RATE
        energy = np.exp(-3.5 * t / duration)
        noise = self.rng.normal(size=len(t))
        wave = band(noise, pitch * .65, pitch * 1.8)
        wave += .48 * band(noise, pitch * 2.3, pitch * 3.9)
        for ratio, amplitude in [(1., .042), (1.63, .021), (3.7, .012)]:
            phase = pitch * ratio * (t + .008 * (1 - np.exp(-40 * t)))
            wave += amplitude * np.sin(2 * np.pi * phase) * energy
        self.add(at, taper(wave * energy, attack, .12), gain)

    def shards(self, at, length, count, rate, gain):
        # Independent recordings of stones skipping on the ground; smaller,
        # faster fragments carry beyond the last large wall contact.
        choices = [.19, 1.70, 3.095, 4.656, 6.223, 8.309, 10.10, 11.68, 13.23,
                   14.95, 16.54, 18.62, 20.03, 21.96, 25.03, 27.917]
        for x in self.rng.uniform(0, 1, count):
            speed = rate * (1 + x * .66) * self.rng.uniform(.64, 1.21)
            level = gain * (1 - .88 * x) * self.rng.uniform(.54, 1)
            self.cut(at + length * x**1.5, "j1022", self.rng.choice(choices),
                     .46, speed, level, 130, 10400)

    def timber(self, b):
        # The joist splits first. Bowing floorboards part under it, then
        # thatch, the roof tiles and the bent halves of the beam come down.
        self.cut(0, "j0518", [8.22, 6.49][b], .30, .79, .88)
        self.cut(.005, "w0", [4.09, 7.38][b], .21, .73, .42)
        self.cut(.03, "j0518", [3.43, 7.43][b], .64, .62, .66, 95, 6200)
        self.cut(.118, "w6", [1.85, 1.257][b], .29, .57, .66)
        self.weight(.105, .65, [98, 87][b], .58, .06)
        self.cut(.145, "j0137", 54.56, .57, .69, .37, 530, 12800)
        self.cut(.176, "j3216", [4.35, 11.45][b], .81, .53, .48, 200, 8700)
        self.shards(.28, 1.47, 21, 1.21, .36)
        self.cut(.364 + b * .045, "w17", .04, .29, .59, .66, 65, 3700)
        self.weight(.405, 1.45, 65, .88, .068)
        self.cut(.428, "j0518", [12.19, 9.82][b], .49, .61, .65)
        self.cut(.492, "w0", [2.04, 5.26][b], .37, .43, .71, 95, 5400)
        self.cut(.558, "j1022", [16.51, 27.89][b], .68, .81, .52)
        self.cut(.61, "j3216", [2.29, 6.43][b], .81, .77, .53)
        self.weight(.67, 1.29, 97, .54)
        self.cut(.76 + b * .08, "w6", [1.26, 2.42][b], .37, .61, .43)
        self.cut(1.08, "w0", [8.30, 9.55][b], .31, .57, .33)
        self.cut(1.19, "j0137", 54.5, .53, .72, .118, 240, 7300)

    def stone(self, b):
        # A run of stressed mortar, then large blocks landing out of step.
        self.masonry = True
        self.cut(.0, "j1022", [16.54, 27.92][b], .68, .81, .79)
        self.cut(.011, "j0518", [6.57, 8.27][b], .21, .54, .37, 300, 6700)
        self.weight(.022, 1.21, [73, 81][b], .63)
        self.cut(.04, "j3216", [3.6, 12][b], .95, .52, .72)
        self.cut(.13, "j0518", [3.45, 7.47][b], .44, .63, .54, 530, 11200)
        self.weight(.17, 1.64, 58, .87, .142)
        self.shards(.10, .76, 18, .9, .47)
        self.cut(.32, "j1022", [20, 11.64][b], .7, .58, .84)
        self.cut(.40 + b * .07, "j1808", 0, .314, .53, .59, 47, 480)
        self.weight(.47, 1.97, [50, 54][b], 1.29, .043)
        self.cut(.58, "j1022", [27.91, 16.53][b], .89, .67, 1.)
        self.cut(.55, "j3216", [5.09, 3.65][b], .99, .86, .99)
        self.cut(.57, "j0137", 54.43, .75, .68, .57, 730, 9600)
        self.shards(.58, 1.7, 48, 1.01, .6)
        self.weight(.72, 1.39, 82, .78)
        self.cut(.94 + b * .07, "j1022", [6.2, 14.93][b], .66, .71, .53)
        self.cut(1.14, "j3216", [9.32, 4.28][b], .82, .74, .31)
        self.weight(.61, 1.7, 139, .46, .021)
        self.cut(.77, "j3216", [4.4, 5.46][b], .76, 1.08, .40, 250, 9100)

    def canvas(self, b):
        self.cut(0, "j0013", [.06, .73][b], .29, .67, .56)
        self.cut(.04, "w6", [.67, 1.85][b], .27, .97, .61)
        self.cut(.12, "j1633", [3.13, 13.89][b], .93, .91, .85, 70, 6300, (.064, .18))
        self.cut(.18, "j0013", [4.78, 5.68][b], .63, .53, .49, 125, 8200)
        self.cut(.26, "j0518", [6.51, 8.18][b], .25, .81, .42)
        self.cut(.41, "w0", [4.77, 6.69][b], .29, .72, .55)
        self.weight(.454, .96, 87, .89, .078)
        self.cut(.56 + b * .08, "w6", [2.42, 3.01][b], .38, .81, .72)
        self.cut(.63, "j0137", 54.43, .86, .85, .38)
        self.cut(.88, "j0013", [2.4, 6.68][b], .39, .67, .31)
        self.shards(.72, .55, 5, 1.3, .16)

    def field(self, b):
        self.cut(0, "j0137", [54.56, 54.83][b], .74, [.89, .75][b], .76)
        self.cut(.027, "w0", [6.69, 2.04][b], .29, .86, .46)
        self.cut(.104, "j3216", [9.32, 5.10][b], .65, .82, .62)
        self.weight(.13, .87, 113, .32, .108)
        self.shards(.3, .59, 6, 1.07, .22)

    def fracture(self, b):
        # Short, dry cue: material starting to give way, not a second explosion.
        self.cut(0, "j0518", [6.51, 8.19][b], .259, .89, .81, 155, 8700)
        self.cut(.03, "j0137", [54.57, 54.88][b], .43, 1.11, .46)
        self.cut(.055, "w6", [1.26, 2.43][b], .19, .74, .48)
        self.shards(.12, .39, 6, 1.22, .37)

    def frame(self, b):
        # Brace lands on the sill. Two unequal taps drive the peg home.
        self.cut(0, "w0", [4.088, 7.38][b], .29, .79, .63, 105, 6200)
        self.cut(.029, "j0518", [3.45, 7.49][b], .23, .71, .18)
        self.cut(.184 + .028*b, "j0005", [1.241, 3.35][b], .22, .93, .78, 141, 8400)
        self.cut(.418 + .051*b, "j0005", [4.57, 1.241][b], .26, .83, 1., 132, 7300)
        self.cut(.411 + .051*b, "w6", [1.26, 2.42][b], .23, .87, .45)

    def beam(self, b):
        # Rope under load, two ends of a heavy beam meeting their mortises.
        self.cut(0, "j0518", [6.47, 8.17][b], .30, .72, .27, 165, 3700)
        self.cut(.014, "j0013", [.06, 2.39][b], .39, .73, .18, 240, 6100)
        self.cut(.218, "w17", .045, .28, [.81, .74][b], .68, 80, 2800)
        self.cut(.25, "w0", [4.77, 5.26][b], .31, .61, .76)
        self.cut(.372 + .023*b, "w0", [8.299, 9.55][b], .32, .73, .59)
        self.cut(.52, "w6", [2.42, 1.85][b], .26, .94, .21)

    def strike(self, b):
        # Untie the lashings, boards settle one on top of another.
        self.cut(0, "j0013", [4.82, 5.63][b], .31, .8, .3, 180, 6100)
        self.cut(.115, "j0518", [6.49, 8.15][b], .22, .95, .29)
        self.cut(.214, "w0", [2.04, 6.69][b], .24, .91, .8, 103, 5900)
        self.cut(.313 + .023*b, "w0", [12.48, 4.08][b], .26, 1.08, .51)
        self.cut(.49, "w6", [1.26, .67][b], .26, 1.12, .23)

    def finish(self, target):
        # Distant diffuse reflections: no hard digital echo. A soft shoulder
        # preserves individually distinct first attacks at an equal body level.
        x = band(self.mix, 38, 15200)
        t = np.arange(samples(.54)) / RATE
        air = self.rng.normal(size=len(t)) * np.exp(-t * 11) * (t > .033)
        x += signal.fftconvolve(band(x, 130, 4200), air)[:len(x)] * .008
        x = taper(x, .002, .135)
        x *= 10**(target / 20) / np.sqrt(np.mean(x*x))
        return (.8 * np.tanh(x / .8)).astype("<f4").tobytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--sources", type=Path, default=ROOT / "tmp/sound42/sources")
    parser.add_argument("--output", type=Path, default=SFX)
    parser.add_argument("--woodwork", action="store_true", help="Render construction cues instead of losses")
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    ff = [args.ffmpeg, "-v", "error", "-nostdin", "-threads", "1"]

    @lru_cache(maxsize=None)
    def read(key):
        info = CATALOG[key]
        path = next((args.sources / key).glob("source.*"), None)
        if not path or hashlib.sha256(path.read_bytes()).hexdigest() != info["downloadSha256"]:
            raise ValueError(f"Missing or incorrect recording {key}: {info['url']}")
        out = subprocess.check_output([*ff, "-i", path, "-ac", "1", "-ar", str(RATE),
                                       "-f", "f32le", "pipe:1"])
        return np.frombuffer(out, dtype="<f4")

    losses = [(Take.timber, 2.29, -22), (Take.stone, 2.65, -21),
              (Take.canvas, 1.85, -24), (Take.field, 1.41, -26), (Take.fracture, .84, -28)]
    raising = [(Take.frame, .88, -27), (Take.beam, 1.05, -26), (Take.strike, .83, -28)]
    prefix = "woodwork" if args.woodwork else "collapse"
    for kind, seconds, rms in (raising if args.woodwork else losses):
        for b in range(2):
            name = f"{prefix}_{kind.__name__}_{b+1:02}.ogg"
            seed = zlib.crc32(name.encode()) & 0x7fff_ffff
            take = Take(seconds, read, seed)
            kind(take, b)
            subprocess.run([*ff, "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "1",
                            "-i", "pipe:0", "-c:a", "libvorbis", "-q:a", "5",
                            "-flags:a", "+bitexact", "-fflags", "+bitexact",
                            "-serial_offset", str(seed), args.output / name],
                           input=take.finish(rms), check=True)


if __name__ == "__main__":
    main()
