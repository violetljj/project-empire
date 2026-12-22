"""曦阳 · Steps from the gate. A wooden descent Eb–Bb–F and the answering flute."""
from pit import player, score, sing
from struck import strike
from musicbox import pitch

# Two interlocking bars. Left mallet every third eighth, right mallet
# answers in another register. Three plus three plus two closes the gate.
STONE = {
    "f": ("F2",  "F3 C4 F4 Bb4 C5"),
    "e": ("Eb2", "Eb3 Bb3 G4 Bb4 Eb5"),
    "b": ("Bb2", "Bb3 F4 Bb4 C5 F5"),
    "c": ("C2",  "C3 G3 Eb4 G4 C5"),
    "g": ("G2",  "G3 C4 G4 Bb4 Eb5"),
}
STAIR = [
    ("f", "Eb5 Bb4 F4 Eb5 F5", "C4 F4 C4 Bb3", "F5/1.5 Eb5/.5 C5"),
    ("b", "C5 G4 Bb4 F5 C5", "F4 Bb3 F4 C4", "Bb4/2 C5 F5/1.5 Eb5/.5 C5"),
    ("e", "Eb5 Bb4 G4 C5 G5", "Eb4 Bb3 Eb4 G4", "Bb5/1.5 G5/.5 Eb5"),
    ("f", "F5 C5 Bb4 F4 C5", "F3 C4 F3 Bb3", "C5/.5 Bb4/.5 G4 F4/2.5"),
    ("g", "G4 C5 Bb4 Eb5 G5", "G3 Bb3 C4 G3", "G5/1.5 Bb5 C6/.5"),
    ("c", "C5 Eb5 G5 Bb5 G5", "G3 C4 G3 Eb4", "C6/2 Bb5 G5/1.5 Eb5/.5 G5"),
    ("b", "F5 Bb4 F4 F5 Bb5", "F4 Bb3 C4 F4", "F5 Bb5/1.5 C6/.5"),
    ("e", "G5 Eb5 Bb4 G4 Eb4", "Bb3 G3 C4 Eb4", "Bb5/.5 G5/.5 Eb5/1.5 C5/.5 Bb4/2"),
    ("c", "G4 C5 Eb5 G5 Eb5", "C3 G3 Eb4 C4", "G4/1.5 Bb4/.5 C5"),
    ("f", "F4 G4 Bb4 C5 F5", "F3 C4 Bb3 C4", "Eb5/1.5 F5/.5 C5/1.5 G4/.5 Bb4"),
    ("b", "F5 C5 Bb4 G4 F4", "Bb3 C4 F4 Bb3", "C5 F5 Bb5"),
    ("g", "Bb4 G4 Eb4 G4 C5", "G3 Eb4 G3 Bb3", "G5/1.5 Eb5/.5 C5 Bb4 G4"),
    ("e", "Eb5 G5 Bb5 G5 Eb5", "Bb3 G3 Eb4 G4", "Eb5 G5 Bb5"),
    ("b", "F5 C5 F4 C5 Bb4", "Bb3 F4 C4 F4", "C6/.5 Bb5/.5 F5/1.5 Eb5/.5 C5/1.5 Bb4/.5"),
    ("c", "C5 G4 Eb4 G4 C5", "C3 G3 Eb4 G3", "G4 C5/1.5 Eb5/.5"),
    ("f", "Eb5 Bb4 F4 C5 F4", "C4 F3 G3 C4", "F5/2 Eb5 Bb4/.5 G4/.5 F4"),
]


def arrange(fight):
    path = list(range(16))
    if fight:
        path[12:12] = [4, 1, 2, 3, 8, 10, 12, 14]
    s = score("阶上群鼓" if fight else "石阶背光", 8*len(path), 139 if fight else 91, 718+fight, 1.04)
    pipe = player(s, "flute", -.22, -1.2, .32, lead=True)
    pluck = player(s, "bass_pizz", .08, -.35)
    clay = player(s, "handdrum", -.29, 4)
    edge = player(s, "wood", .28, -3.2)
    hide = player(s, "drum", .02, 6.8 if fight else 3.5, .52)
    gourd = player(s, "shaker", .41, -3.8)
    hum = player(s, "cellos", .18, -2.3, .59)
    if fight:
        low = player(s, "bass", .08, 1, .59)
        call = player(s, "horn", -.06, 1.85, .58)
        file = player(s, "cellos_spic", -.21, -1)
        high = player(s, "flute_stac", .28, -3)
        roll = player(s, "drum_roll", .12, 5, .6)
    for i, n in enumerate(path):
        t = i*8
        if i%4 == 0:
            s.mark(t, ("城门","高阶","影子","旗手","俘虏","天顶")[i//4])
        code, tune, reply, air = STAIR[n]
        root, chord = STONE[code]
        keys = chord.split()
        v = (86,84,91,81,92,96,89,94,71,65,73,86,94,88,97,89,76,84,91,86,99,93,89,81)[i] if fight else (
             59,54,58,50,68,71,63,67,43,52,51,57,65,72,68,57)[i]
        thin = i in (8,9,10)
        drop = i%4 == 3
        # Don't double the flute. The key melody comes forward when it breathes.
        for j,(off,key) in enumerate(zip((0,1.5,3,4.5,6), tune.split())):
            if j>=3 and drop:
                break
            if thin and j in (0,3):
                continue
            key = pitch(key) - (12 if n not in (5,6,12) else 0)
            strike(s,"wood",t+.048+off,key,v+(5 if j in (0,3) else -3),.22)
            if fight and j in (1,4) and not thin:
                strike(s,"wood",t+off+.327,key,v-23,.26)
        for j,(off,key) in enumerate(zip((.5,2,4,5.5), reply.split())):
            if not drop or j<2:
                strike(s,"wood",t+off+.042,key,v+(4 if off==4 else 0),-.35)
        if not drop and (fight or n%2):
            strike(s,"wood",t+7.03,keys[3],v-12,-.06)
            strike(s,"wood",t+7.52,keys[2],v-16,.05)
        if n%2 or thin or fight and i not in (0,12,20):
            sing(pipe,t+(1.14 if n%2 else 4.67),air,v-3,gate=.925)
        if i not in (3,9,15):
            hum.note(t+.21,keys[0],6.84,v-13,shape=[-6,1,-3])
            if n in (2,4,7,10,12,14):
                hum.note(t+2.27,keys[1],5.31,v-14,shape=[-4,0,-6])
        pluck.note(t+.026,root,1.32,v+4)
        if not drop:
            pluck.note(t+3.02,root,.87,v-6).note(t+5.53,root,1.06,v-2)
        # A small drum fills the gaps in the wooden figure, not on top of it.
        if not thin:
            hide.note(t+.05,36,1.16,v+3)
            grid = (.5,1,2.5,3,3.5,5,6.5,7,7.5) if fight else (.5,2.5,5,7)
            for j,off in enumerate(grid):
                if drop and off>3.5:
                    break
                clay.note(t+off+.064,41,.25,v-3 if j%3==0 else v-14)
                if j%2==1:
                    gourd.note(t+off-.27,82,.27,v-12)
            if n in (1,2,5,7,10,12,13) or fight:
                for off in (1.53,3.06,6.08):
                    if off < 5 or not drop:
                        edge.note(t+off,76,.33,v-9)
            if fight:
                hide.note(t+3.03,36,.65,v-6)
                if not drop:
                    hide.note(t+4.54,36,.93,v-3).note(t+6.06,36,.88,v)
                    for off, k in zip((3.75,4.25,5.75), (3,4,3)):
                        high.note(t+off,'C5' if keys[k]=='G4' else keys[k],.21,v-11)
                for j,off in enumerate((0,1.5,3,4,4.5,5.5,6,7.5)):
                    if not drop or off<4:
                        file.note(t+off+.048,keys[(0,1,0,0,1,2,0,1)[j]],.38,v+3)
        if fight:
            low.note(t+.02,root,5.63 if not drop else 3.82,v-4,shape=[1,-5,-1])
            if not thin and (i % 2 == 0 or i in (5,7,13,21)):
                high_call = {"f":"C4","e":"Bb3","c":"G3","b":"F4","g":"D4"}[code]
                call.note(t+.03,high_call,2.89,v-2,shape=[1,-1,-7])
                call.note(t+3.15,keys[0],3.88,v-9,shape=[-6,1,-2])
            elif not drop:
                call.note(t+4.16,keys[1],3.68,v-3,shape=[-14,-3,0])
        if fight and drop:
            roll.note(t+4.03,36,3.81,v-4,shape=[-12,-4,2])
            for j,off in enumerate([5,6,6.5,7.33]):
                clay.note(t+off,41,.36,v-18+4*j)
    return s
