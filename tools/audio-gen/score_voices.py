"""A small deterministic, stereo chamber ensemble for the desktop score.

The original instruments are synthesized: plucked strings with position notches,
flutes with an air column, bowed / brass / vocal formants and struck resonators.
"""
from functools import lru_cache
import math
import zlib

import numpy as np

RATE = 48_000
TAU = 2 * math.pi
PLUCKS = {"zither", "pipa", "oud", "harp", "lyre", "lute", "hammered"}
WINDS = {"bamboo", "panpipe", "horn", "lur", "bow", "chant"}
DRUMS = {"hide", "frame", "grain", "clay", "taiko", "anvil", "bronze"}


def noise(seed, n, period):
    rng = np.random.default_rng(seed)
    knots = rng.standard_normal(n // period + 2).astype("f")
    return np.interp(np.arange(n) / period, np.arange(len(knots)), knots).astype("f")


def envelope(t, length, attack, release):
    return (np.minimum(t / attack, 1) ** 1.15 *
            np.minimum(np.maximum(length - t, 0) / release, 1) ** 1.35)


@lru_cache(maxsize=256)
def voice(kind, midi, millis, colour):
    length = millis / 1000
    hz = 440 * 2 ** ((midi - 69) / 12)
    seed = zlib.crc32(f"{kind}:{midi}:{colour}".encode())
    rng = np.random.default_rng(seed)
    t = np.arange(max(32, round(length * RATE)), dtype="f") / RATE
    drift = colour - 1
    f = hz * 2 ** (drift * .0014)
    signal = np.zeros_like(t)
    if kind in PLUCKS:
        # Harmonics progressively damp on the bridge. Two slightly independent
        # strings sound together on the oud and paired hammered dulcimer.
        pick, decay = {"zither": (.18, 1.36), "pipa": (.12, .76), "oud": (.22, .87),
                       "harp": (.29, 1.51), "lyre": (.23, 1.16), "lute": (.26, .96),
                       "hammered": (.17, 1.44)}[kind]
        stretch = .00019 if kind in ("hammered", "zither") else .000025
        bend = (.012 if kind == "zither" else .004) * f * .08 * (1 - np.exp(-t / .08))
        for h in range(1, 14):
            if f*h > RATE*.44:
                break
            freq = f * h * math.sqrt(1 + stretch*h*h)
            phase = TAU*(freq*t + h*bend)
            strength = math.sin(math.pi*h*(pick+.009*drift))/(h**1.20)
            ring = np.sin(phase)
            if kind in ("oud","hammered"):
                ring = ring*.72 + .28*np.sin(phase*1.0018+.15)
            signal += strength*ring*np.exp(-t*(1.9+h*.69)/decay)
        signal += .036*noise(seed,len(t),4)*np.exp(-t/.018)
        signal *= envelope(t,length,.0035,min(.10,length*.34))
    elif kind in WINDS:
        attack, release = {"bamboo": (.070,.14), "panpipe": (.045,.11),
                           "horn": (.13,.18), "lur": (.11,.17),
                           "bow": (.12,.16), "chant": (.18,.27)}[kind]
        attack,release=min(attack,length*.26),min(release,length*.42)
        vibrato=np.clip((t-.10)*3.2,0,1)*(.0023 if kind!="bow" else .0034)
        phase=TAU*f*t - f*vibrato/(5.1+.14*drift)*np.cos(TAU*(5.1+.14*drift)*t)
        phase+=.020*np.sin(TAU*.83*t+rng.uniform(0,TAU))
        if kind in ("bamboo","panpipe"):
            breath=noise(seed,len(t),5)-noise(seed+1,len(t),18)*.24
            air=.035 if kind=="bamboo" else .070
            signal=np.sin(phase)+.25*np.sin(2*phase+.32)+.13*np.sin(3*phase)
            signal+=.053*np.sin(4*phase)*np.exp(-t/.39)+air*breath
            signal+=.105*breath*np.exp(-t/.065)
        else:
            formants={"chant": ((590,160),(1080,270),(2460,370)),
                      "bow": ((430,175),(1150,430),(2350,630)),
                      "horn": ((475,210),(920,350),(1660,430)),
                      "lur": ((380,185),(825,285),(1520,475))}[kind]
            n = 25 if kind=="chant" else 16
            for h in range(1,n):
                if h*f>12000:
                    break
                body=sum(math.exp(-.5*((h*f-c)/width)**2)*amp for (c,width),amp
                         in zip(formants,(1,.64,.32)))
                power=1.10 if kind=="bow" else 1.35
                level=(.26+body)/(h**power)
                if kind in ("horn","lur"):
                    level*=1+(.33 if h>=3 else 0)*np.exp(-t/.21)
                signal+=level*np.sin(h*phase+(.15 if h%2==0 else 0))
            if kind=="chant":
                # A second throat a few cents below, with independently moving vowel.
                signal=.78*signal+.17*np.sin(phase*.9984)+.06*np.sin(2*phase*.9984)
            elif kind=="bow":
                signal+=.032*noise(seed,len(t),6)*(.45+.55*np.exp(-t/.15))
        signal*=envelope(t,length,attack,release)*(.93+.07*np.sin(TAU*.91*t+.24))
    elif kind in ("marimba","bell","anvil","bronze"):
        modes={"marimba":((1,1,1.31),(3.94,.41,.36),(9.82,.12,.14)),
               "bell":((1,.75,1.63),(2.40,.56,1.12),(2.98,.31,.61),(4.14,.21,.42)),
               "anvil":((1,.78,.21),(1.62,.63,.125),(2.37,.41,.095),(3.73,.23,.073)),
               "bronze":((1,.87,.96),(1.49,.49,.60),(2.41,.36,.31),(3.89,.22,.21))}[kind]
        for ratio,gain,decay in modes:
            signal+=gain*np.sin(TAU*f*ratio*t+.13)*np.exp(-t/decay)
        signal+=.060*noise(seed,len(t),3)*np.exp(-t/.012)
        signal*=envelope(t,length,.003,min(.16,length*.30))
    elif kind in DRUMS:
        base={"hide":85,"frame":114,"grain":610,"clay":172,"taiko":68}[kind]*(2**((midi-48)/18))
        sweep=TAU*base*(t+.036*(1-np.exp(-t/.042)))
        ring=(np.sin(sweep)+.41*np.sin(sweep*1.57)+.18*np.sin(sweep*2.39))
        body=.21 if kind in ("taiko","hide") else .13
        signal=ring*np.exp(-t/body)+.33*noise(seed,len(t),6)*np.exp(-t/.045)
        if kind=="grain":
            signal=noise(seed,len(t),4)*np.exp(-t/.09)
        signal*=envelope(t,length,.003,min(.09,length*.25))
    else:
        raise KeyError(kind)
    peak=max(.18,float(np.max(np.abs(signal))))
    return (signal/peak).astype("f")


class Ensemble:
    def __init__(self, seconds, loop):
        self.frames=round(seconds*RATE)
        self.loop=loop
        self.dry=np.zeros((self.frames,2),dtype="f")
        self.events=0
        self.instruments=set()

    def note(self,kind,midi,start,length,level,pan,colour=1):
        if level<=0 or length<=0:
            return
        # Quantise release to 20ms to reuse note resonators without quantising the score's timing.
        tone=voice(kind,int(midi),max(40,round(length*50)*20),colour%3)
        self.events+=1
        self.instruments.add(kind)
        angle=(pan+1)*math.pi/4
        gains=(level*math.cos(angle),level*math.sin(angle))
        start=round(start*RATE)
        if self.loop:
            start%=self.frames
        if start<0 or start>=self.frames:
            return
        n=min(len(tone),self.frames-start)
        for ch,gain in enumerate(gains):
            self.dry[start:start+n,ch]+=tone[:n]*gain
            if self.loop and n<len(tone):
                self.dry[:len(tone)-n,ch]+=tone[n:]*gain

    def finish(self,room):
        dry=self.dry
        wet=dry.copy()
        # Asymmetric stone/timber reflections and a sparse diffuse tail; wrap
        # looped reverberation so the downbeat doesn't open in an empty room.
        reflections=((.029,.104),(.046,.088),(.071,.072),(.092,.058),(.136,.053),
                     (.184,.045),(.237,.039),(.313,.031),(.406,.025),(.519,.020),
                     (.653,.014),(.827,.009),(.991,.006))
        for i,(delay,gain) in enumerate(reflections):
            for ch in (0,1):
                lag=round(RATE*delay*room+(ch*.0061*RATE if i%3==0 else 0))
                src=dry[:,(ch+i+1)%2]
                wet[lag:,ch]+=src[:-lag]*gain*.75
                if self.loop:
                    wet[:lag,ch]+=src[-lag:]*gain*.75
        result=np.tanh(wet*1.46).astype("f")
        if not self.loop:
            n=min(int(RATE*.72),self.frames//4)
            result[-n:]*=np.linspace(1,0,n,dtype="f")[:,None]
            result[:70]*=np.linspace(0,1,70,dtype="f")[:,None]
        return result
