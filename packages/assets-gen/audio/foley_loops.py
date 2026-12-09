"""Circular battlefield layers and work cycles; none is a looped one-shot."""
from array import array
import sys

from task285_sfx import RATE, Take

# Durations A/B, then whole-loop gated BS.1770 LUFS at unity playback gain.
LOOPS = {
    "battle.light": ((5.60, 6.20), -24.0),
    "battle.medium": ((6.30, 6.84), -23.6),
    "battle.heavy": ((7.20, 6.60), -22.2),
    "work.woodcut": ((3.48, 3.87), -24.0),
    "work.mine": ((3.63, 3.29), -22.2),
    "work.farm": ((3.86, 4.11), -21.0),
    "work.slaughter": ((3.32, 3.76), -21.2),
}


def scuffle(t, at, pitch, gain):
    t.impact(at, "heel", pitch, gain, 1.06)
    t.rub(at, .108, gain*1.06, 135, 1650, .43, attack=.1)


def skirmish(t, at, pitch, strength):
    t.impact(at,"blade",pitch,strength,.70)
    t.rub(at,.055,strength*.69,380,2610,.63,attack=.09)
    t.impact(at+.055,"board",pitch*.39,strength*.62,.78)


def battle_light(t, duration, b):
    # Individual distant exchanges, separated by open air. A softer answering
    # knock comes from a second, lower register rather than a copy/echo.
    times = ((.09,.88,1.36,2.47,3.13,4.36,5.07),(.06,1.05,1.77,2.20,3.43,4.18,5.70))[b]
    for i, at in enumerate(times):
        level = (.38,.60,.31,.87,.51,.72,.38)[i]
        skirmish(t,at, t.rng.uniform(295,650),level)
        if i % 3 == b:
            t.impact(at+.14,"peg",278+i*32,level*.64,.91)
    for at in (.53, duration*.42, duration*.78, duration-.25):
        t.rub(at,.508,.26,220,1500,.66,17,.42,.33)
    # Air absorption softens the bright edge of the more distant metal.
    filtered = 0.
    for i, x in enumerate(t.data):
        filtered += .177*(x-filtered)
        t.data[i] = filtered


def battle_medium(t, duration, b):
    # Shield rims, swinging buckles and shoulders. Breathing spaces make room
    # for light and heavy, which the native mixer layers, rather than replaces.
    groups = ((.08,.78,1.42,2.47,3.49,4.42,5.31,5.89),
              (.07,.70,1.69,2.33,3.50,4.82,5.56,6.23))[b]
    for i, at in enumerate(groups):
        weight = (.74,.51,.86,.62,.71,.88,.43,.61)[i]
        t.impact(at,"board",148+i%3*39,weight,1.26)
        t.rub(at,.115,weight,235,2360,.49,attack=.09)
        if i % 2 == b:
            t.impact(at+.116,"chain",650+i*70,weight*.55,.90)
            t.rub(at+.081,.22,weight*.50,570,2970,.64,45,.69)
        else:
            scuffle(t,at+.105,142,weight*.71)
            t.impact(at+.249,"peg",390,weight*.37,.86)
    t.rub(duration-.21,.435,.48,247,2030,.67,28,.65)


def battle_heavy(t, duration, b):
    # Lower register only: a moving mass, ground shudders and cascading grit.
    groups = ((.06,.57,1.34,1.83,2.95,3.49,4.31,5.07,5.93,6.61),
              (.09,.48,1.19,1.92,2.57,3.47,4.06,4.79,5.57,6.14))[b]
    for i, at in enumerate(groups):
        weight = (.76,.41,.89,.54,.69,.92,.58,.82,.65,.45)[i]
        t.impact(at,"heel",t.rng.uniform(66,96),weight,1.96)
        t.impact(at+.024,"board",t.rng.uniform(93,139),weight*.64,1.35)
        t.rub(at,.31,weight*1.32,85,1470,.42,18,.53,.09)
        if i % 3 != b:
            scuffle(t,at+.151,105+i%2*23,weight*.64)
            t.rub(at+.178,.30,weight*.62,330,2710,.49,42,.67)
    t.rub(duration-.31,.59,.67,110,1190,.72,17,.48,.32)


def woodcut(t, duration, b):
    # A measured axe bite, rebound, fiber split; the second turn lifts a chip.
    strokes = ((.14,.91,1.67,2.83),(.19,.86,1.96,2.67,3.35))[b]
    for i, at in enumerate(strokes):
        force = (.73,.91,.62,1.,.78)[i]
        t.rub(at-.11,.112,force*.53,330,2140,1.94,attack=.55)
        t.impact(at,"board",133 + 16*(i%3),force,1.30)
        t.impact(at+.006,"peg",363 + 22*i,force*.58,.47)
        t.rub(at,.085,force*.85,410,3480,.41,attack=.065)
        if i % 2 == b:
            t.rub(at+.083,.198,.61,460,2910,.63,78,.90,.13)
            t.impact(at+.24,"peg",604,.18,.47)
    t.rub(duration-.23,.36,.21,320,1880,.57,22,.45)


def mine(t, duration, b):
    # High mineral ping and irregular chattering spall, less low-end than wood.
    strikes = ((.11,.76,1.72,2.28,3.13),(.14,.90,1.37,2.41,2.86))[b]
    for i, at in enumerate(strikes):
        force = (.84,.55,.93,.62,.77)[i]
        freq = (780,649,886,724,829)[(i+b)%5]
        t.impact(at,"blade",freq,force*.76,1.44)
        t.impact(at+.002,"peg",371,force*.75,.64)
        t.rub(at,.061,force,710,5580,.53,attack=.05)
        chips = 2 + (i+b)%3
        for j in range(chips):
            delay = .073 + j*.069 + t.rng.uniform(-.016,.027)
            t.impact(at+delay,"peg",t.rng.uniform(480,1270),force*.23/(1+j*.47),.36)
        if i in (1,4):
            t.rub(at+.119,.286,.49,570,3540,.65,46,.68)
    t.rub(duration-.16,.31,.22,510,2260,.60,41,.60)


def farm(t, duration, b):
    # Curved swath through stalks, dry seed-head flutter, hoe shifting soil.
    strokes = ((.05,1.03,1.87,2.96),(.07,.85,2.08,3.26))[b]
    for i, at in enumerate(strokes):
        drag = (.53,.43,.67,.52)[(i+b)%4]
        t.rub(at,drag,1.,550,4210,.50,31+7*i,.61,.33)
        for j in range(4):
            rustle = at+.064+j*(drag*.13)+t.rng.uniform(0,.016)
            t.rub(rustle,.049,.49,1370,5880,.57,attack=.18)
        t.impact(at+drag*.66,"heel",173+i*10,.47,.59)
        t.rub(at+drag*.65,.168,.82,145,1700,.49,48,.72,.12)
    t.rub(duration-.22,.40,.40,340,2320,.8,35,.64)


def slaughter(t, duration, b):
    # A block rather than a log: short dry blade contacts, a scrape across the
    # flat worktop and a separate, thin honing pass. No long timber resonance.
    strokes = ((.09,.38,1.16,1.43,2.43),(.12,.69,.92,1.90,2.25,3.06))[b]
    for i, at in enumerate(strokes):
        weight = .66 if (i+b)%2 else .93
        t.impact(at,"board",243+14*(i%3),weight,.47)
        t.impact(at+.002,"blade",1260-42*i,weight*.26,.36)
        t.rub(at,.096,weight*.96,416,3140,.43,attack=.08)
    for at in ((.59,1.75,2.70),(1.29,2.58,3.28))[b]:
        t.rub(at,.258,.74,880,4580,1.56,64,.61,.26)
        t.impact(at+.215,"chain",1450,.12,.43)
    t.rub(duration-.15,.29,.27,630,2820,.66,31,.52)


ACTIONS = {
    "battle.light": battle_light, "battle.medium": battle_medium,
    "battle.heavy": battle_heavy, "work.woodcut": woodcut,
    "work.mine": mine, "work.farm": farm, "work.slaughter": slaughter,
}


def render(event, variant, seed):
    durations, _target = LOOPS[event]
    duration = durations[variant]
    size = round(duration*RATE)
    # Articulate past the downbeat, then fold the preceding cycle's release
    # onto this one's beginning. Turning this into a fade-out would create a
    # conspicuous hole each time the runtime restarts the looping source.
    take = Take(duration+1., seed)
    ACTIONS[event](take, duration, variant)
    samples = take.data[:size]
    for i, residual in enumerate(take.data[size:]):
        samples[i] += residual
    # Put the file seam between gestures, inside the background/release.
    cut = round((.043 if variant == 0 else .051)*RATE)
    samples = samples[cut:]+samples[:cut]
    scale = 21800 / max(map(abs,samples))
    pcm = array("h",(round(value*scale) for value in samples))
    if sys.byteorder == "big":
        pcm.byteswap()
    return pcm.tobytes()
