"""赤铁 · The quiet stroke is always a little late. The anvil keeps the time."""
from pit import player, score, sing
from struck import strike

# Harmony, horn call, and answer at the other end of the shop.
ROWS = [
    ("a","_/.5 A3+6/.8 _/.7 A3/.65 _/.35 C4/1.8 _/.7 B3 A3/.9","C5/.5 B4/.5 A4 E5"),
    ("f","_ F3/1.5 A3+4 _ C4/2 E4/.6","F5 E5/.5 C5/.5 A4"),
    ("g","B3/1.6 _/.9 B3/.7 _/.8 G3/1.5 D3/1.2","B4 D5/1.5 G4/.5"),
    ("a","_/.5 A3/1.75 _/1.25 A3/.7 _/.8 A3/1.5","E5/1.5 C5/.5 B4/.5 A4/.5"),
    ("c","C4/.62 _/.38 C4 G3/1.5 _/.5 E4/1.4 D4 C4","G5 E5/.5 G5/.5 C5"),
    ("g","B3 D4/2 _ G3/.5 A3/.5 B3/1.5","D5 B4/.5 D5/.5 A4"),
    ("d","A3/1.5 D4/.7 _/.8 F4/1.25 E4/.75 D4","D5/.5 E5/.5 F5 D5"),
    ("e","E3/.5 _/.5 E3/.5 _/.5 B3/2 G3 E3/1.6","B4/.5 D5/.5 E5/1.5 D5/.5"),
    ("f","F3/1.7 _/.8 C4/1.5 A3/.5 G3/.5 F3/1.6","A4/1.5 C5/.5 F5"),
    ("d","_ A3 D4/2 _/.5 C4 A3/1.3","A4 F5/.5 E5/.5 D5"),
    ("c","G3/.7 _/.3 C4/1.3 _/.7 G4/1.5 E4 D4","E5 C5/.5 A4/.5 G4"),
    ("g","B3 D4/.5 B3/.5 G3/2 D3/1.6","D5/1.5 G5/.5 D5"),
    ("a","A3/.8 _/.2 A3 C4/2 B3/.5 G3/.5 A3/1.6","E5 C5/.5 B4/.5 A4"),
    ("f","F4/1.5 E4/.5 C4 A3/1.8 G3 A3","F5/.5 E5/.5 C5/1.5 A4/.5"),
    ("e","B3/1.5 _/.5 B3/.5 _/.5 E4/1.5 D4/.5 B3/1.5","E5/.5 D5/.5 B4 G4"),
    ("a","A3/2.8 _/.7 A3/.5 _ E3/1.2","A4 E5/1.6"),
]
CHORDS = {
    "a": ("A1", "A2 E3 A3 C4 E4 A4", "A4"),
    "f": ("F1", "F2 C3 F3 A3 C4 F4", "C5"),
    "g": ("G1", "G2 D3 G3 B3 D4 G4", "G4"),
    "d": ("D2", "D3 A3 D4 F4 A4 D5", "A4"),
    "e": ("E2", "E3 B3 E4 G4 B4 E5", "E4"),
    "c": ("C2", "C3 G3 C4 E4 G4 C5", "G4"),
}


def arrange(fight):
    route = list(range(16))
    if fight:
        route[12:12] = [0, 2, 5, 6, 4, 8, 9, 14]
    s = score("铁流出城" if fight else "风箱未歇", len(route)*8, 144 if fight else 92, 1570+fight, 1.26)
    horn = player(s, "horn", -.14, 1.6 if fight else 0, .28, lead=True)
    pipe = player(s, "flute", .36, -.7, .29, lead=True)
    bass = player(s, "bass_pizz", .13, 1.3)
    strings = player(s, "cellos_spic" if fight else "cellos_pizz", -.28, .3, .33)
    brace = player(s, "violins_spic" if fight else "violins_pizz", .24, -1.7)
    wood = player(s, "wood", -.33, -2)
    thump = player(s, "drum", -.07, 7 if fight else 2.8)
    fire = player(s, "handdrum", .27, 1.5)
    cable = player(s, "cellos", -.02, -3 if fight else -1.5, .51)
    steel = player(s, "violins", -.4, -3 if fight else -4.7, .53)
    if fight:
        beam = player(s, "violas", .16, -3.5, .53)
        snare = player(s, "drum_roll", -.24, 3, .64)
        flash = player(s, "cymbal", .2, 1.5)
    for i, row in enumerate(route):
        t = i*8
        code, call, answer = ROWS[row]
        root, stack, plate = CHORDS[code]
        k = stack.split()
        v = (81,79,85,77,80,86,90,91,64,66,74,82,94,87,90,92,79,87,88,94,100,96,93,88)[i] if fight else (
             54,58,62,57,67,63,74,67,50,52,55,59,69,75,73,56)[i]
        if i%4 == 0:
            s.mark(t, ("起锤","鼓风","淬火","重铸","出炉","列车")[i//4])
        quiet = i in (8,9,10)
        if quiet or fight and i in (16,17):
            sing(pipe,t+.072,call,v+2,octave=1)
            if i != 9:
                horn.note(t+5.04, k[2], 2.71, v-8)
        else:
            sing(horn,t+.045,call,v+4,gate=.88)
            if i%2 or fight and i not in (0,12):
                sing(pipe,t+4.545 if i%2 else t+.24,answer,v-3,gate=.79)
        # The upper string hangs over each new bass as a suspension.
        if i not in (3, 8, 9):
            pedal = {"a":"B4", "f":"G4", "c":"D5", "g":"A4", "d":"E5", "e":"F5"}[code]
            high = {"a":"A4", "f":"F4", "c":"C5", "g":"G4", "d":"D5", "e":"E5"}[code]
            steel.note(t+.075,pedal,2.35,v-15,shape=[-6,.5,-1])
            steel.note(t+2.44,high,4.92,v-9,link=True,shape=[-1,1,-7])
            if fight and i in (2,6,11,12,15,18,20,22):
                sing(steel,t+7.41,high+"/.23 "+pedal+"/.26",v-2)
        breath = min(7.88, s.end-t-.12) if not quiet else 3.22
        cable.note(t+.09,k[0],breath,v-1,shape=[-3,2,-3])
        if i not in (3,7,15,23):
            cable.note(t+4.1,k[1],3.8,v-8,shape=[-4,2,-1])
        # Bellows in two straight halves, while the hammer skips the second beat.
        bass.note(t+.035,root,1.15,v+1)
        if row not in (3,15):
            bass.note(t+4.02,root,1.24,v-5)
        if i%4 == 2 or fight and i not in (8,9):
            bass.note(t+6.47,root,.66,v-11)
        grid = [(0,0), (1.5,1), (2.5,2), (4,0), (5.5,1), (7,2)]
        if quiet:
            grid = [(.5,0), (2,2), (4.5,1), (6,3)]
        elif fight:
            grid = [(0,0),(.5,1),(1.5,1),(2,0),(3,2),(3.5,1),(4,0),(5,0),(5.5,1),(6.5,2),(7,1),(7.5,0)]
        for j,(off,n) in enumerate(grid):
            if i%4==3 and off>5:
                continue
            strings.note(t+off+.063,k[n],.34 if fight else .58,v+(3 if off%2==0 else -7))
            if not quiet and off in (1.5,3,5.5,7):
                brace.chord(t+off+.12,k[3:5],.28,v-7,roll=.014)
            if j in (0,2) and i%4!=3:
                wood.note(t+off+.13,76,.25,v-15)
        if not quiet and i%4!=3:
            strike(s,"iron",t+.018,plate,v+11,-.24)
            if i%2 or fight:
                strike(s,"iron",t+3.03,plate,v-16,.29)
            if fight and i in (4,6,12,14,18,20,22):
                strike(s,"iron",t+6.53,k[4],v-6,-.16)
        if i not in (3,8,9):
            thump.note(t+.024,36,1.22,v+2)
            if fight:
                thump.note(t+4.07,36,1,v-3)
                if i%4!=3:
                    thump.note(t+6.54,36,.77,v-7)
        for j,off in enumerate((1.54,3.1,4.55,5.04,6.03,7.53)):
            if (fight or j in (1,4)) and not quiet:
                fire.note(t+off,41,.31,v-2-(j%2)*8)
        if fight:
            if i in (1,4,6,7,11,12,14,16,17,18,20,21,22):
                beam.note(t+.14,k[3],3.56,v-16).note(t+4.04,k[4],3.6,v-9)
            if i%4==3:
                snare.note(t+5.03,36,2.85,v-5,shape=[-15,-3,2])
            if i in (4,12,20):
                flash.note(t+.12,49,2,v)
    return s
