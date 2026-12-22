"""玄曜 · Lantern watch. D E F# A B painted in upward thirds.

The zheng is heard first and last. At the turn of each eight-bar verse
the bowed voice comes close, then leaves the same step to the flute.
"""
from pit import player, score, sing

COURT = {
    "d": ("D2","D3","A3","D4","F#4","A4","B4","D5"),
    "b": ("B1","B2","F#3","B3","D4","F#4","A4","B4"),
    "e": ("E2","E3","B3","E4","F#4","B4","D5","D5"),
    "a": ("A1","A2","E3","A3","B3","D4","E4","A4"),
    "f": ("F#2","F#3","A3","D4","F#4","A4","B4","D5"),
}
# Six quarter beats. A four-stroke figure ascends; inverting it at
# the end of the long arch leaves D high above the same open string.
TOWER = [
    ("d","D4/.66 F#4/.67 A4/.67 D5/3.42","D4/.67 F#4/.66 A4/.67 D5/3.39"),
    ("a","_/1.58 B4/1.42 A4 E4/1.5","_/1.1 B4/2.36 _/.54 A4/1.7"),
    ("e","E4 F#4/.67 A4/.33 B4/2.55 D5/.5","E4 F#4 E5/2.2 D5/.4 B4/.8"),
    ("d","A4 D4/2.65 B3/.35 A3/1.45","A4/2.63 F#4/.37 D4/2.26"),
    ("b","B3/.67 D4/.67 F#4/.66 B4/2.2 A4/.4 F#4","B4/.67 D5/.66 E5/.67 F#5/3.33"),
    ("f","A4/2 F#4/.5 E4/.5 D4/2.4","E5/2.67 D5/.33 A4/2.33"),
    ("a","E4/.5 F#4/.5 A4 B4/1.5 A4/.5 E4","B4/1.5 A4/.5 E4/2 F#4 A4/.5"),
    ("d","F#4/.5 E4/.5 D4/2 A3/2.33","F#4/1.5 E4/.5 D4/3.18"),
    ("b","B3/2 D4/.5 F#4/.5 A4/2","D5/.67 E5/.66 F#5/.67 B5/3"),
    ("a","E4/1.5 A4/.5 B4 A4/2.67","A5/2.5 E5/.5 F#5/.5 E5/.5 D5/1.45"),
    ("d","D4/.75 F#4/.75 A4/.75 B4/.75 D5/2.47","D5/1.5 E5/.5 F#5 A5/2.33"),
    ("e","B4/2 A4/.5 F#4/.5 E4/2.31","B5/1.67 A5/.33 F#5/.5 E5/.5 B4/2"),
    ("f","F#4/.67 A4/.66 B4/.67 D5/2 A4","F#4/1.5 A4/.5 D5/3.3"),
    ("b","D5 F#4 B4/1.5 A4/.5 F#4","F#5/1.5 E5/.5 D5 B4/2.47"),
    ("e","E4/2 B4/1.5 A4/.5 F#4","E5/.75 D5/.25 B4 A4 F#4/2.64"),
    ("a","E4/.67 F#4/.66 A4/.67 B4/2.5 A4","E4/1.5 F#4/.5 A4/3.45"),
    ("d","A4 F#4/.5 E4/.5 D4 A3/.5 D4/.5 F#4","D5/2.22 A4/.38 B4/1.4 F#4/1.5"),
    ("f","A4/.67 B4/.66 D5/.67 A4/2.72","A4/1.5 F#4/.5 D4 E4/2.6"),
    ("a","B4/1.33 A4/.67 E4/1.5 F#4/.5 A4","E4/.67 F#4/.66 A4/.67 B4/3"),
    ("d","F#4 E4/1.5 D4/2.75","A4/1.5 E4/.5 D4/3.33"),
]


def arrange(fight):
    route = list(range(20))
    if fight:
        route[16:16] = [4,5,2,3,8,9,14,15,0,1,12,13]
    s = score("雁翎阵" if fight else "更楼听雨",6*len(route),146 if fight else 88,399+fight,1.73)
    z = player(s,"guzheng",-.19,-1.5,.38,lead=True)
    d = player(s,"dizi",.2,-1.95,.5,lead=True)
    e = player(s,"erhu",.08,.65,.31,lead=True)
    silk = player(s,"cellos",.26,-2.8,.53)
    b = player(s,"bass_pizz",-.02,-.15)
    drum = player(s,"drum",.08,9.1 if fight else 3.3)
    clack = player(s,"wood",-.29,-4.2)
    if fight:
        stroke = player(s,"violins_spic",-.29,-1.8)
        bow = player(s,"cellos_spic",.2,-.95)
        low = player(s,"bass",-.015,-.33,.5)
        flash = player(s,"cymbal",.33,-4,.63)
        rush = player(s,"drum_roll",.06,6,.48)
        clapper = player(s,"handdrum",-.22,5.23)
    for i,n in enumerate(route):
        t = i*6
        if i%4==0:
            s.mark(t,("更楼","西门","登台","烽烟","晓月","回廊","号令","开门")[i//4])
        c,lace,tune = TOWER[n]
        bass,k,f,r,g,h,y,p = keys = COURT[c]
        v = (96,90,88,83,97,86,95,91,86,89,93,99,83,79,73,83,
             91,95,89,83,95,100,98,91,104,89,94,98,90,93,86,89)[i] if fight else (
            71,62,66,59,67,63,70,66,75,74,78,75,58,52,61,66,73,69,63,57)[i]
        still = i in ((12,13,14,15) if fight else (3,7,12,13,19))
        # Main zheng strokes and a second hand an octave below.
        if i%8 not in (5,6) or n in (5,14,18):
            sing(z,t+.065,lace,v+1,gate=.98)
        for j,off in enumerate([.06,1.01,2.56,3.04,4.54,5.1,5.52]):
            if still and j or not fight and j in (1,4,6):
                continue
            z.note(t+off+.018,(k,f,r,k,f,g,h)[j],min(1.21,s.end-t-off-.02),v-17+(4 if j in (0,3) else 0))
        if i in (3,7,15,23,27):
            # Finger sweep on five neighbouring strings, no chromatic scale.
            for j,idx in enumerate((1,2,3,4,5)):
                z.note(t+5.27+j*.132,keys[idx],.71,v-19+4*j)
        if n in (1,2,3,6,7,12,13,14,15,16,17,18,19):
            sing(e,t+.236,tune,v-6,gate=.945)
        if n in (0,1,4,5,8,9,10,11) or i>=24 and n in (12,13,18):
            # The bamboo's bottom is G4; lift entire replies, not isolated notes.
            upper = int(n in (0,12,18))
            if n==0 and i==0:
                d.note(t+2.31,"D5",3.28,v-10,shape=[-9,-1,-5])
            else:
                sing(d,t+.134,tune,v-6,gate=.936,octave=upper)
        if not still or i%2==0:
            silk.note(t+.18,k,5.61,v-10,shape=[-8,1,-4])
            if n in (1,4,6,8,9,12,14,16,17):
                silk.note(t+1.13,f,4.59,v-14,shape=[-11,0,-4])
        b.note(t+.052,bass,1.55,v-3)
        if n%4!=3 and not still:
            b.note(t+3.052,bass,1.06,v-8)
            if n%2==0 or fight:
                clack.note(t+1.6,76,.33,v-7).note(t+4.56,76,.32,v-14)
        if not fight:
            if n in (0,2,4,6,8,9,10,11,14,16,17,18):
                drum.note(t+.108,36,1.03,v)
            if n in (6,10,11,16,18):
                drum.note(t+4.58,36,.73,v-8)
            continue
        low.note(t+.04,bass,5.35,v-8,shape=[1,-6,-1])
        if not still:
            for j,off in enumerate((0,.5,1,2,2.5,3,4,4.5,5,5.5)):
                if n%4==3 and j>=5:
                    break
                bow.note(t+off+.032,(k,f,k,r,f,k,f,r,f,k)[j],.363,v-6+(8 if j in (0,3,5,8) else 0))
                if j in (1,3,4,6,8):
                    stroke.note(t+off+.045,(r,g,h,g,r,h,y,g,g,r)[j],.345,v-3)
                if j in (1,2,4,6,7,9):
                    clapper.note(t+off+.07,41,.28,v-9)
            for j,off in enumerate((.06,1.53,2.04,3.02,4.56,5.08)):
                if n%4!=3 or j<3:
                    drum.note(t+off,36,.9,v+(4,-9,-2,0,-6,-4)[j])
            if i in (0,8,16,24,28):
                flash.note(t+.132,49,1.24,v-8)
        if i%4==3:
            rush.note(t+3.21,36,2.68,v-7,shape=[-12,-6,1])
    return s
