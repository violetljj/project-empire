"""Three small resonators not in the sample score: anvil, hardwood and gut.

Ratios and damping are independent for each participating mode. In particular
the high bar modes must not ring as long as the iron, or be heard as alarms.
"""
from functools import lru_cache
import numpy as np
from musicbox import pitch

SR = 48000
MODES = {
    # gain, duration, contact, [(relative frequency, weight, amplitude decay)]
    "iron": (.183, 2.10, .19, [
        (1, .32, .27), (1.012, .14, .29), (2.15, .24, .15), (2.93, .36, .23),
        (3.011, .17, .12), (4.21, .14, .074), (6.16, .12, .05), (8.89, .05, .032)]),
    "wood": (.192, 1.38, .14, [
        (1, 1, .185), (3.98, .34, .038), (4.04, .15, .027),
        (9.32, .115, .037), (11.2, .082, .021)]),
    "skin": (.31, .94, .34, [
        (1, .86, .126), (1.595, .52, .094), (2.136, .27, .071),
        (2.65, .15, .054), (2.937, .12, .04), (3.57, .13, .031)]),
    "gut": (.143, 1.92, .123, [
        (1, .71, .29), (1.003, .31, .25), (2.002, .32, .22),
        (2.006, .17, .17), (3.003, .28, .15), (4.01, .086, .109),
        (5.015, .15, .081), (6.02, .1, .045), (9.05, .099, .032)]),
}


def strike(song, kind, at, note, v, pan):
    assert 0 <= at < song.end and 0 < v < 128 and -1 <= pan <= 1
    if not hasattr(song, "strikes"):
        song.strikes = []
    song.strikes.append((kind, at, pitch(note), v, pan))


@lru_cache(maxsize=80)
def voice(kind, key, hand):
    gain, span, contact, modes = MODES[kind]
    hz = 440 * 2**((key-69+hand*.014)/12)
    rng = np.random.default_rng(290170+key*10+hand)
    t = np.arange(round(SR*span), dtype=float) / SR
    # The first impact tightens a membrane momentarily. Integrate the
    # changing frequency; a pitch step would click on the second cycle.
    cycles = t + .0048 * (1 - np.exp(-t/.018)) if kind == "skin" else t
    x = np.zeros_like(t)
    for i, (ratio, weight, decay) in enumerate(modes):
        f = hz * ratio
        if f > 17000:
            continue
        attack = rng.uniform(.8, 1.13) if i else 1
        fall = decay * (330/hz)**.18
        x += attack*weight*np.exp(-t/fall)*np.sin(2*np.pi*f*cycles + rng.uniform(-.45, .45))
    knock = rng.normal(size=len(t))
    x += contact*np.exp(-t/.006)*np.convolve(knock, [.21,.32,.27,.20], mode="same")
    x *= gain * (1-np.exp(-t*1370)) * np.minimum(1, (span-t)*22)
    return x.astype("f")


def add_resonance(bus, song, report):
    events = getattr(song, "strikes", ())
    if not events:
        return
    rng = np.random.default_rng(song.seed+82128)
    stage = np.zeros_like(bus)
    for kind, at, key, v, pan in events:
        x = voice(kind, key, int(rng.integers(3))) * (v/91)**1.68
        j = round(SR * (at*60/song.tempo[0][1]+rng.uniform(.0002,.009)))
        for ch, side in enumerate((-1,1)):
            delay = 0 if pan*side>=0 else int(abs(pan)*23)
            k = j+delay
            stage[k:k+len(x),ch] += x*np.sqrt(1+side*pan)
    bus += stage
    # A few staggered, lateral returns on the same stage as the sampled parts.
    for delay, amount in [(1131,.121),(1811,.095),(2933,.075),(4587,.048),(7103,.033),(9869,.016)]:
        bus[delay:] += amount*stage[:-delay, ::-1]
    report["players"]["resonance"] = dict(name=sorted({e[0] for e in events}),
                                         peak=float(abs(stage).max()), n=len(events))
    voice.cache_clear()
