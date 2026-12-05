"""Short, non-vocal RTS gestures and their fixed-window playback calibration."""

import math
import subprocess


# Dry impacts share TASK-253's materials. Continuous layers below give leather,
# breath, rubbing timber, sailcloth and a drawn blade different articulations.
IMPACTS = {
    "select.villager": (.265, [(.086,"wood",264,.19),(.157,"hide",228,.16)]),
    "select.foot": (.235, [(.017,"hide",113,1.05),(.036,"stone",410,.19),
                           (.083,"iron",954,.075)]),
    "select.mounted": (.316, [(.205,"hide",136,.17),(.232,"iron",1240,.08)]),
    "select.siege": (.332, [(.013,"wood",196,.37),(.223,"wood",126,.63),
                            (.257,"hide",83,.24)]),
    "select.ship": (.268, [(.047,"snap",371,.23),(.158,"snap",490,.40)]),
    "select.building": (.252, [(.005,"wood",187,.97),(.014,"hide",97,.31),
                               (.108,"wood",279,.47),(.130,"wood",124,.19)]),
    "order.move": (.210, [(.002,"hide",154,.75),(.085,"wood",248,.68),
                          (.100,"stone",473,.21)]),
    "order.attack": (.301, [(.018,"hide",263,.17),(.137,"iron",1050,.37),
                            (.148,"iron",1622,.13)]),
}
EVENTS = (*IMPACTS, "ui.click")


# (onset, duration, gain, initial/final low-pass Hz, flutter Hz, depth).
# A moving passband and a shaped air envelope keep these from becoming bleeps.
FRICTION = {
    "select.villager": [(0,.151,1.20,900,1750,24,.36),(.102,.127,.52,1350,650,19,.49)],
    "select.foot": [(0,.061,.35,700,1700,45,.22)],
    "select.mounted": [(.008,.244,1.65,1170,530,28,.90),(.167,.112,.45,830,430,23,.66)],
    "select.siege": [(.035,.202,1.48,1330,590,94,.95)],
    "select.ship": [(0,.103,1.28,730,2500,14,.32),(.095,.165,1.07,3100,810,12,.23)],
    "order.move": [(.060,.082,.38,640,1580,36,.20)],
    "order.attack": [(0,.159,1.10,1320,5100,72,.45)],
}


def friction(samples, event, rng, rate):
    """Air/textile excitation: two one-pole filters and a rough rolling envelope."""
    for start, length, level, first, last, flutter, depth in FRICTION.get(event, ()):
        start = round(start * rate * rng.uniform(.95, 1.05))
        count = min(round(length * rate * rng.uniform(.94, 1.04)), len(samples)-start)
        flutter *= rng.uniform(.92, 1.10)
        fast = slow = phase = 0.
        for i in range(count):
            u = i/(count-1)
            cutoff = first * (last/first)**u
            fast += (1-math.exp(-math.tau*cutoff/rate)) * (rng.uniform(-1,1)-fast)
            slow += (1-math.exp(-math.tau*.24*cutoff/rate)) * (fast-slow)
            phase += math.tau * flutter * (1-.32*u)/rate
            grain = (1-depth) + depth * (.5+.5*math.sin(phase))**2
            envelope = math.sin(math.pi*u)**.78 * (1.25-.5*u)
            samples[start+i] += level * envelope * grain * 4*(fast-slow)


def measure(ffmpeg, source):
    """Decoded 48 kHz mono, one 400 ms BS.1770 K-weighted momentary block."""
    filters = ("asetpts=N/SR/TB,apad=whole_len=19200,atrim=end_sample=19200,"
               "ebur128=metadata=1,ametadata=mode=print:key=lavfi.r128.M:file=-")
    result = subprocess.run([ffmpeg,"-nostdin","-v","error","-i",str(source),"-af",filters,
                             "-f","null","-"],capture_output=True,text=True,check=True)
    blocks = [line for line in result.stdout.splitlines() if line.startswith("lavfi.r128.M=")]
    return float(blocks[-1].partition("=")[2])


def reference_energy(ffmpeg, audio, variants):
    blocks = [measure(ffmpeg, audio/name) for name in variants]
    return 10*math.log10(sum(10**(value/10) for value in blocks)/len(blocks))
