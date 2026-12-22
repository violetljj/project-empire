"""紫宸 · The bronze doors. A low ison answers the court's F–G–F–Eb–D recitation."""
from pit import player, score, sing


# Low roots and the changing upper colour. The cathedral pedal stays D even
# when the opposite choir answers in Eb. All times below are in quarter notes.
PILLARS = {
    "d": ("D2", "D3 A3 D4 F4 A4", "A3"),
    "g": ("G2", "G3 Bb3 D4 G4 Bb4", "G3"),
    "e": ("Eb2", "Eb3 Bb3 Eb4 G4 Bb4", "Bb3"),
    "c": ("C2", "G3 C4 Eb4 G4 C5", "G3"),
    "b": ("Bb2", "F3 Bb3 D4 F4 Bb4", "F3"),
    "a": ("A2", "A3 D4 F4 A4 D5", "A3"),
}
# Each arch is eight beats, but the two choirs breathe out of phase.
WATCH = [
    ("d", "F4+4/1.5 G4/.5 F4/1.5 Eb4/.5 D4-6/3", "D3/3 A3/2 F3 Eb3"),
    ("e", "_/1 G4/2 Bb4/1.5 A4/.5 G4/2", "Eb3/2 Bb3 G3/1.5 F3/.5 Eb3/2"),
    ("d", "F4/3 Eb4 D4-9/2", "_/1 D3/2 F3/1.5 G3/.5 A3/2"),
    ("g", "_/1.5 Bb4/.5 A4/2 G4 F4 D4", "D3/2 G3/2 Bb3/2 A3"),
    ("c", "G4 C5/2 Bb4/.5 A4/.5 G4/1.5 Eb4", "C3/2 G3 Eb3/2 F3 G3"),
    ("b", "F4 Bb4/2.5 C5/.5 D5/1.5 C5 Bb4/.5", "Bb3/2 F3 D3/1.5 F3/.5 Bb3/2"),
    ("e", "Bb4 A4/.5 G4/.5 F4/.5 G4/1.5 Eb4/2.5", "Eb3/1.5 F3/.5 G3/2 Bb3 G3 Eb3"),
    ("a", "F4/2 Eb4 D4-5/3", "A3/2 F3 Eb3/2 D3/2"),
    ("g", "_/2 G4/1.5 A4/.5 Bb4/1.5 G4/.5 F4", "G3 D4/3 Bb3 A3 G3"),
    ("e", "Eb5/2 D5/1.5 Bb4/.5 G4 A4 Bb4", "Eb3/2 Bb3 Eb4/2 D4 Bb3"),
    ("d", "D5/1.5 C5/.5 A4 F4 G4/.5 A4/.5 F4/2", "D3/1.5 A3/.5 D4/2 A3/2 F3"),
    ("d", "Eb4/1.5 F4/.5 Eb4/2 D4-10/2.5", "A3/2 Bb3 A3/2 F3 Eb3"),
]
MARCH = [
    ("d", "F4+7/1.5 G4/.5 F4 Eb4 D4/2 _/.5 A4/.5 G4"),
    ("g", "Bb4 D5/2 C5 Bb4/.5 A4/.5 G4/2"),
    ("e", "G4/.5 A4/.5 Bb4+4/2 G4 Eb5/1.5 D5/.5 Bb4"),
    ("d", "A4/.5 Bb4/.5 A4 F4/1.5 Eb4/.5 D4/2"),
    ("d", "D5/2 Eb5/.5 D5/.5 C5 A4+6/1.5 G4/.5 F4"),
    ("b", "Bb4/.5 C5/.5 D5/1.5 F5/.5 D5 C5/1.5 Bb4/.5 F4"),
    ("c", "G4 C5+6/1.5 Bb4/.5 A4 G4/2 Eb4"),
    ("a", "F4/.5 G4/.5 A4 F4 Eb4 D4/3"),
    ("g", "G4/1.5 A4/.5 Bb4 D5/2 Bb4/1.5 A4/.5"),
    ("b", "F4 D4 F4/1.5 G4/.5 Bb4/2 C5"),
    ("e", "Eb5/3 D5 Bb4/1.5 G4/.5 Bb4"),
    ("d", "A4+4/1.5 G4/.5 F4/2 Eb4 D4/2"),
    ("c", "G4 Bb4/.5 C5/.5 Eb5+7/2 D5/1.5 C5/.5 G4"),
    ("g", "Bb4/1.5 A4/.5 G4/.5 A4/.5 Bb4 D5/2 G5"),
    ("e", "Eb5 D5 C5/.5 Bb4/.5 A4/.5 Bb4/.5 G4/1.5 F4/.5 Eb4"),
    ("a", "F4/2 A4/2 D5/1.5 C5/.5 A4"),
    ("b", "D5/1.5 Eb5/.5 D5 C5 Bb4+6/2 F4"),
    ("g", "G4/.5 A4/.5 Bb4 D5/2 C5/.5 Bb4/.5 A4 G4"),
    ("e", "F4/.5 G4/.5 Bb4/2 A4 G4/.5 F4/.5 Eb4/2"),
    ("d", "D4/3 A4/1.5 G4/.5 F4 Eb4"),
]


def arrange(fight):
    lines = MARCH if fight else WATCH
    s = score("铜门列阵" if fight else "守夜晚祷", 8*len(lines), 124 if fight else 76, 912+fight, 2.34)
    upper = player(s, "violins" if fight else "violas", -.23, 1, .29, lead=True)
    solo = player(s, "cello", .18, 1, .23, lead=True)
    low = player(s, "bass", .12, 1, .5)
    choir = player(s, "cellos", .25, -2, .62)
    harp = player(s, "harp", -.31, -.7, .28)
    drum = player(s, "drum", .02, 6 if fight else 1, .68)
    bronze = player(s, "triangle", .37, 1, .7)
    ison = player(s, "horn", -.15, -1 if fight else -4, .57)
    if fight:
        arch = player(s, "cellos_spic", -.04, 2)
        bows = player(s, "violins_spic", -.3, -2)
        roll = player(s, "drum_roll", -.16, 4, .65)
        hands = player(s, "handdrum", -.3, 1, .46)
        light = player(s, "cymbal_roll", .27, 3, .67)
    for i, line in enumerate(lines):
        t, code, melody = i*8, line[0], line[1]
        base, chord, pedal = PILLARS[code]
        notes = chord.split()
        voice = (78,74,80,82,89,85,81,72,63,66,75,83,89,94,89,82,91,84,81,68)[i] if fight else (
            57,63,53,58,69,71,66,50,55,79,70,48)[i]
        if i % 4 == 0:
            s.mark(t, ("铜门","执盾","行廊","反攻","归阵")[i//4])
        inner = fight and 8 <= i <= 10
        if inner:
            sing(solo,t+.035,melody,voice+5,octave=-1)
            upper.note(t+.24, notes[3], 5.31, voice-22)
        else:
            sing(upper,t+.065,melody,voice)
        if not fight:
            sing(solo,t+.19,line[2],voice-4)
        elif not inner and i%4 != 3:
            sing(solo,t+3.82, ("D3 A3/.5 Bb3/.5 A3/1.55", "G3 D4/1.6 Bb3",
                               "Eb3/1.5 Bb3/.5 G3 Eb3/.65")[i%4],voice-7)
        low.note(t+.012,base,6.75 if not fight or inner else 3.24,voice-6)
        if i%4 != 3:
            choir.note(t+.15,pedal,5.6 if not fight else 3.54,voice-17)
        if i not in ((7, 10, 19) if fight else (2, 7, 11)):
            tone = {"c":"G3", "e":"Eb3", "b":"F3"}.get(code, "D3")
            ison.note(t+4.03,tone,4.4 if i%4 < 3 else 3.84,voice-9,shape=[-7,1,-5])
        if i%4 in (0,2):
            bronze.note(t+(.1 if i%4==0 else 5.53),81,1.2,voice-12)
        harp.fan(t+.21,notes[:4],.69 if fight else 1.22,voice-14,d=1.75)
        harp.note(t+4.51,notes[4],1.32,voice-10).note(t+5.53,notes[2],1.51,voice-16)
        if not fight or inner:
            if i not in (2,7,11):
                drum.note(t+.05,36,1.23,voice-4)
            if i in (1,5,9):
                drum.note(t+5.57,36,1,voice-14)
        else:
            for j, off in enumerate((0,1.5,3,4,5.5,6,7.5)):
                if i%4 == 3 and off>5:
                    break
                k = (0,1,0,2,1,0,1)[j]
                arch.note(t+off+.018,notes[k],.35,voice + (7 if j in (0,3) else -6))
                if i in (2,4,5,6,12,13,14,16,17):
                    bows.note(t+off+.045,notes[k+2],.25,voice-4)
            drum.note(t+.06,36,1.47,voice+4).note(t+3.02,36,.62,voice-13)
            if i%4 != 3:
                for j, off in enumerate((.05,1.46,2.94,4.47,5.98,6.49,7.02)):
                    if i in (0,1,5,16,17,18) or j in (1,3,6):
                        hands.note(t+off,41,.44,voice - (5 if j%2 else 1))
                drum.note(t+5.49,36,.77,voice-4)
            elif i < 18:
                if i in (3,11,15):
                    light.note(t+4.48,49,3.46,voice-2,shape=[-16,-5,0])
                roll.note(t+5.04,36,2.86,voice-2,shape=[-14,-7,1])
    return s
