"""TASK-285: hand-scored, non-vocal foley; each event has two separate takes.

Render with generate.py --high-frequency-only. All timings and resonance
frequencies are for the nominal 48 kHz recording, before client pitch jitter.
"""
from array import array
import math
import random
import sys

RATE = 48_000
TAU = math.tau
DURATION = {
    "ui.click": (.100, .098),
    "select.villager": (.298, .312),
    "select.foot": (.303, .284),
    "select.mounted": (.356, .375),
    "select.siege": (.365, .382),
    "select.ship": (.385, .354),
    "select.building": (.309, .291),
    "order.move": (.236, .247),
    "order.attack": (.321, .304),
    "building.complete": (.740, .715),
    "alert.under_attack": (.826, .795),
    "age.up": (1.100, 1.055),
}

# First 400 ms at unity gain. Feedback (selection, orders, clicks) uses the
# existing unit.hit-relative target in generate.py, including the bus gains.
NOTICE_LUFS = {"building.complete": -21.1, "alert.under_attack": -15.8, "age.up": -18.0}

# Inharmonic material responses: frequency ratio, level, amplitude e-fold time.
MODES = {
    "peg": ((1,.92,.032),(2.93,.48,.018),(4.61,.27,.011),(7.12,.12,.006)),
    "board": ((1,.65,.073),(1.66,.51,.048),(3.79,.42,.025),(5.52,.17,.013)),
    "hoof": ((1,.83,.047),(1.63,.62,.026),(2.76,.36,.019),(5.15,.17,.012)),
    "heel": ((1,1,.044),(2.07,.29,.022),(4.7,.22,.011)),
    "brass": ((1,.74,.111),(1.54,.43,.084),(3.23,.36,.058),(5.93,.15,.026)),
    "chain": ((1,.62,.056),(1.87,.52,.039),(3.43,.29,.027),(4.72,.26,.014)),
    "blade": ((1,.70,.103),(1.43,.4,.078),(2.84,.40,.054),(4.23,.19,.025)),
    "bell": ((.5,.30,.20),(1,.83,.33),(1.194,.43,.273),(1.50,.41,.19),(2.05,.24,.15),(2.67,.32,.109),(3.92,.21,.061)),
}


class Take:
    def __init__(self, duration, seed):
        self.data = array("d", [0.0]) * round(duration * RATE)
        self.rng = random.Random(seed)

    def impact(self, at, material, pitch, gain, damping=1.):
        """A short contact physically exciting several independently damped modes."""
        start = round(at * RATE)
        pitch *= self.rng.uniform(.985, 1.015)
        for ratio, weight, decay in MODES[material]:
            decay *= damping * self.rng.uniform(.94, 1.06)
            count = min(len(self.data) - start, round(6.5 * decay * RATE))
            phase = self.rng.uniform(-.35, .35)
            step = TAU * pitch * ratio / RATE
            envelope = gain * weight
            attenuation = math.exp(-1 / (decay * RATE))
            attack = .0018 if material != "bell" else .0045
            for i in range(count):
                self.data[start+i] += min(1, i / (attack * RATE)) * envelope * math.sin(phase)
                envelope *= attenuation
                phase += step

    def rub(self, at, dur, gain, low, high, end_scale=1., roll=0., grain=.55, attack=.22):
        """A shaped band of noise with a moving passband and irregular stick-slip."""
        start = round(at * RATE)
        count = min(len(self.data)-start, round(dur * RATE))
        run = math.exp(math.log(end_scale)/max(1, count))
        fast = slow = phase = rough = 0.
        cutoff = 1.
        # One-pole low-pass difference suppresses DC; Hz values set the material.
        for i in range(count):
            u = i / max(1, count - 1)
            white = self.rng.uniform(-1, 1)
            fast += (1-math.exp(-TAU*high*cutoff/RATE)) * (white-fast)
            slow += (1-math.exp(-TAU*low*cutoff/RATE)) * (fast-slow)
            rough += .02 * (white-rough)
            phase += TAU * roll * (1-.3*u+.9*rough) / RATE
            profile = min(u / attack, 1.)**.77 * min((1-u)/(1-attack), 1.)**1.19
            pulse = (1-grain) + grain * (.5+.5*math.sin(phase))**2 if roll else 1.
            self.data[start+i] += gain * 3 * (fast-slow) * profile * pulse
            cutoff *= run

    def drip(self, at, freq, gain):
        """Very small rising cavity chirp; no shared sample or synthesized voice."""
        start = round(at * RATE)
        phase = 0.
        for i in range(min(len(self.data)-start, round(.043*RATE))):
            t = i / RATE
            phase += TAU*freq*(1+.42*(1-math.exp(-110*t)))/RATE
            self.data[start+i] += gain*min(1., t/.0017)*math.exp(-t/.009)*math.sin(phase)

    def room(self, amount):
        # The notices carry a short stone-room reflection; high-frequency input
        # gestures stay close and dry. Never re-process an earlier echo.
        dry = self.data[:]
        for seconds, level in ((.033,.67),(.057,.44),(.092,.28)):
            delay = round(seconds*RATE)
            state = 0.
            for i in range(len(dry)-delay):
                state += .24*(dry[i]-state)
                self.data[i+delay] += amount*level*state

    def pcm(self):
        # Taper the boundary beyond the visible/physical gesture, not the attack.
        for i in range(round(.030*RATE)):
            self.data[-i-1] *= (i/(.030*RATE))**1.5
        peak = max(map(abs,self.data))
        raw = array("h",(round(x*23000/peak) for x in self.data))
        if sys.byteorder == "big":
            raw.byteswap()
        return raw.tobytes()


def select(t, role, b):
    if role == "villager":
        # Woven basket against rough linen, with reed ribs catching in the weave.
        t.rub(.003,.156,.73,420,3300,.55,53,.61)
        for i, at in enumerate((.045,.072,.103,.142) if not b else (.028,.052,.097,.141)):
            t.impact(at, "peg", 730-i*57, .11+i*.018, .42)
        t.rub(.146,.122,.46,270,1800,.64,24,.55)
        t.impact(.196+.012*b,"board",268,.20,.63)
    elif role == "foot":
        # Boot settling in grit, then a little articulated mail at the shoulder.
        t.impact(.006,"heel",105+13*b,.94)
        t.rub(.002,.099,1.18,170,1450,.55,36,.43,.09)
        for i,at in enumerate((.081,.099,.127,.162) if not b else (.060,.086,.111,.147)):
            t.impact(at,"chain",1190+217*(i%3),(.19,.25,.15,.09)[i],.62)
        t.rub(.089,.115,.29,1050,4700,.7,88,.72)
    elif role == "mounted":
        # A hollow heel/toe pair, followed by the saddle taking weight.
        for at,pitch,level in ((.008,154,.82),(.050+.012*b,224,.48),(.148+.014*b,169,.63)):
            t.impact(at,"hoof",pitch,level)
            t.rub(at,.046,.54*level,320,1760,.52,attack=.12)
        t.rub(.100,.164,.63,380,2180,.60,65,.87)
        t.impact(.232-.008*b,"brass",995,.12,.64)
    elif role == "siege":
        # A loaded timber axle: individual grain breaks accelerate into a stop.
        t.impact(.005,"board",135,.44)
        for i in range(7):
            at=.032 + .024*i + (.0025*i if b else .0007*i*i)
            t.impact(at,"peg",267+i*13,.19-.009*i,.53)
        t.rub(.024,.195,1.03,285,1680,.72,90,.92,.17)
        t.impact(.237+.012*b,"board",107,.87)
        t.impact(.266+.010*b,"brass",676,.12,.73)
    elif role == "ship":
        # Line against a wooden cleat, wash down the hull, a couple of drips.
        t.rub(.004,.125,.79,485,2750,.52,76,.77)
        t.impact(.029+.010*b,"board",208,.39,.75)
        t.rub(.114,.191,1.01,520,4350,.48,11,.58,.36)
        t.drip(.229-.022*b,780+90*b,.35)
        t.drip(.268+.008*b,1140-100*b,.22)
    elif role == "building":
        # The heavy latch lifts, the sounding board answers, the catch seats.
        t.impact(.009,"peg",387+14*b,.71)
        t.impact(.015,"board",143,.85)
        t.rub(.047,.102,.39,220,1720,.71,48,.78)
        t.impact(.145-.017*b,"board",198,.78)
        t.impact(.150-.017*b,"brass",738,.12,.59)


def score(event, variant, seed):
    b = variant - 1
    t = Take(DURATION[event][b],seed)
    if event.startswith("select."):
        select(t,event.removeprefix("select."),b)
    elif event == "ui.click":
        # A sprung wood/brass detent: one crisp snap, a much softer release.
        t.rub(.001,.017,.97,990,6400,.55,attack=.08)
        t.impact(.002,"peg",690+60*b,.68,.36)
        t.impact(.008,"board",307+21*b,.44,.55)
        t.impact(.024+.006*b,"brass",1280,.12,.31)
    elif event == "order.move":
        # Two brushed bootfalls: a short pickup and a heavier forward landing.
        for at, pitch, strength in ((.002,174,.53),(.101-.016*b,128,.92)):
            t.rub(at,.087,strength*1.04,210,2160,.53,29,.45,.12)
            t.impact(at+.006,"heel",pitch,strength*.74)
        t.rub(.124,.067,.36,460,2890,.59,44,.52)
    elif event == "order.attack":
        # Steel pulled through a scabbard: brightening draw and one guard stop.
        t.rub(.002,.157,1.09,510,2050,2.55,83,.38,.46)
        t.impact(.145-.008*b,"blade",1010+57*b,.56,.77)
        t.impact(.149-.008*b,"heel",238,.39,.69)
        t.rub(.150,.063,.29,660,3520,.62,attack=.10)
    elif event == "building.complete":
        # Framing mallet: two fitting taps, a final seated peg with a broad
        # timber resonance. The last little metal bounce is the tool set down.
        for at,pitch,weight in ((.008,325,.48),(.115+.013*b,385,.38),(.284-.018*b,194,.95)):
            t.impact(at,"peg",pitch,weight)
            t.impact(at+.006,"board",pitch*.53,weight*.68,1.28)
            t.rub(at,.054,weight*.49,395,2740,.61,attack=.1)
        t.impact(.361+.015*b,"brass",772,.24,1.16)
        t.room(.24)
    elif event == "alert.under_attack":
        # Two forceful blows on the same watch bell, not a pitched fanfare.
        pitch=742-36*b
        for at, level in ((.007,.89),(.258-.025*b,1.0)):
            t.impact(at,"bell",pitch,level,.77)
            t.impact(at+.009,"peg",445,.17,.49)
            t.rub(at,.030,.23,760,3970,.71,attack=.12)
        t.room(.27)
    elif event == "age.up":
        # A low ceremonial bronze/gong onset blooms into one wider, higher
        # interval. A sparse punctuation leaves the separate civ stinger room.
        root=347-18*b
        t.rub(.002,.126,.22,170,1560,.68,23,.42)
        for at,freq,level in ((.021,root,.67),(.198+.020*b,root*1.5,.97)):
            t.impact(at,"bell",freq,level,1.24)
            t.impact(at+.021,"brass",freq*1.011,level*.22,1.85)
        t.room(.33)
    return t.pcm()
