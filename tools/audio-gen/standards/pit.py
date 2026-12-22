"""The stage stays fixed between cues. Pitch symbols use middle C = C4."""
from silk9 import Song

# patch: playing style / program / initial level / high pass. The low drum
# leaves headroom for siege, and the metal hits stay below tactical alarms.
PATCHES = {
    "violins": ("bow", 48, -2, 135),
    "violas": ("bow", 48, -1, 95),
    "cellos": ("bow", 48, -2, 58),
    "bass": ("bow", 43, -2, 40),
    "cello": ("solo", 42, -1, 65),
    "violin": ("solo", 40, -1, 150),
    "cellos_spic": ("short", 48, -1, 70),
    "cellos_pizz": ("pluck", 45, 0, 65),
    "bass_pizz": ("pluck", 45, 0, 35),
    "violins_pizz": ("pluck", 45, 0, 175),
    "violins_spic": ("short", 48, -1, 145),
    "harp": ("pluck", 46, 1, 95),
    "flute": ("wind", 73, -2, 210),
    "flute_stac": ("short", 73, -3, 220),
    "horn": ("brass", 60, -3, 88),
    "dizi": ("wind", 73, -3, 220),
    "erhu": ("solo", 110, -2, 185),
    "guzheng": ("pluck", 107, 0, 120),
    "drum": ("kit", 0, -3, 41),
    "drum_roll": ("kit", 0, -6, 41),
    "handdrum": ("kit", 0, -3, 90),
    "triangle": ("kit", 0, -12, 720),
    "wood": ("kit", 0, -8, 310),
    "shaker": ("kit", 0, -8, 500),
    "cymbal_roll": ("kit", 0, -12, 420),
    "cymbal": ("kit", 0, -12, 470),
}


def score(name, beats, tempo, seed, hall):
    return Song(name, beats, tempo, seed=seed, tail=5.5, target=-18,
                hall={"rt60": hall, "wet": .92})


def player(song, patch, pan, gain=0, depth=.38, *, name=None, lead=False):
    art, program, trim, cutoff = PATCHES[patch]
    return song.part(name or patch, patch, style=art, gain=trim+gain, pan=pan, depth=depth,
                     program=program, jitter=5 if art in ("kit", "short") else 9,
                     highpass=cutoff, role="lead" if lead else "support",
                     yield_db=0 if lead else 1.35)


def sing(part, start, notes, velocity, stretch=1, gate=.955, octave=0):
    """A monophonic line. Space separates attacks, /n gives beats; +NN or -NN is an accent."""
    joined = False
    t = start
    for word in notes.split():
        key, _, length = word.partition("/")
        d = float(length or 1) * stretch
        if key != "_":
            p, accent = key[:2+int(key[1:2] in ("#", "b"))], 0
            if len(key) > len(p):
                accent = int(key[len(p):])
            if octave:
                p = p[:-1] + str(int(p[-1])+octave)
            part.note(t, p, d*gate, velocity+accent, link=joined)
        t += d
        joined = key != "_"
    return t
