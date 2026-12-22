"""新月 · Gut courses, hand drums and a long trail of unanswered questions.

Ten-beat phrases. F and G-sharp turn sharply around the open E of the lute.
The caravan walks in 3+2+2+3; when it runs the steps turn into a gallop.
"""
from pit import player, score, sing
from struck import strike
from musicbox import pitch

DUST = {
    "e": ("E2","E3","B3","G#4"),
    "f": ("F2","F3","C4","A4"),
    "d": ("D2","D3","A3","F4"),
    "a": ("A1","A2","E3","C4"),
    "c": ("C2","C3","G#3","E4"),
    "b": ("B1","B2","F3","D4"),
}

# The answering bow enters behind the upstroke. Alternate short replies
# with extended vocal phrases; leave space at the end of the last group.
ROAD = [
    ("e","E4 F4/.5 G#4/.5 A4/1.5 B4/.5 A4/.5 G#4 F4/.5 E4/2 B3/1.5",
     "_/3 A4/1.5 G#4/.5 F4/2 E4/2"),
    ("d","D4/1.5 A3/.5 D4 F4/.5 G#4/.5 A4/2 F4 E4/.5 D4/.5 A3",
     "_ E4/.5 F4/.5 G#4 A4/2 D5/2 C5 A4/1.5"),
    ("a","A3 B3 C4/1.5 B3/.5 A3 E4/.5 F4/.5 A4 G#4/.5 A4/.5 B4/1.5",
     "A4/2 B4 C5/1.5 D5/.5 E5/3 G#4 A4/.5"),
    ("e","B4/.5 A4/.5 G#4/1.5 A4/.5 F4 G#4/.5 F4/.5 E4/2.5 B3/.5 E3",
     "B4 G#4/2 A4 G#4 F4/1.5 E4/2"),
    ("f","F4/1.5 E4/.5 F4 A4 C5 A4/.5 B4/.5 A4/.5 G#4/.5 F4/2",
     "_/2 A4/2 F5/2 E5/.5 D5/.5 C5 A4/1.5"),
    ("e","G#4 B4/.5 A4/.5 G#4 E4/1.5 D4/.5 E4/.5 F4/.5 G#4 A4/.5 B4/.5 E5",
     "B4/3 A4 G#4/1.5 F4/.5 E4/3"),
    ("c","C5/1.5 B4/.5 C5 E5/.5 D5/.5 C5/1.5 B4/.5 G#4 E4 C4",
     "_ C5 G#4/2 E4/1.5 G#4/.5 B4/2 C5"),
    ("d","D4 A4/.5 G#4/.5 F4/2 D4 A3/.5 D4/.5 F4/1.5 E4/.5 D4",
     "D5/2.5 E5/.5 F5/1.5 D5/.5 B4 A4/2"),
    ("b","B3 C4/.5 D4/.5 F4/2 E4/.5 D4/.5 C4 D4/1.5 B3/.5 F3",
     "F4/.5 A4/.5 B4/2 D5 C5 B4 F4/2.5"),
    ("e","E3/1.5 B3/.5 E4 G#4/.5 A4/.5 B4/.5 A4/.5 F4 E4/2.5",
     "E4/1.5 F4/.5 G#4 B4/2.5 A4/.5 G#4 F4/.5 E4/2"),
    ("a","E4/1.5 A4/.5 C5 B4 A4/1.5 E4/.5 A4 G#4/.5 A4/.5 C5",
     "A4/1.5 B4/.5 C5 E5/1.5 A5/.5 G#5 E5/2"),
    ("f","A4 C5/.5 B4/.5 A4/1.5 F4/.5 A4 F4 E4/.5 F4/.5 D4/.5 E4/.5 F4",
     "F5/3 E5/.5 F5/.5 C5 B4 A4/2 G#4"),
    ("d","D5 C5/.5 B4/.5 A4 D5/.5 C5/.5 A4/2 F4/.5 E4/.5 F4 D4",
     "A4/2 F4/2 A4 D5/1.5 C5/.5 A4"),
    ("e","E4/.5 F4/.5 G#4 A4 B4/.5 A4/.5 G#4 F4/.5 G#4/.5 F4 E4/2",
     "B4/1.5 A4/.5 G#4 F4/2 E4/3"),
]


def courses(s,t,phrase,v,pan,tremble):
    for word in phrase.split():
        key,_,duration = word.partition("/")
        beats = float(duration or 1)
        strike(s,"gut",t,key,v+(5 if beats>1 else 0),pan)
        if tremble and beats>=1.5:
            for j in range(1,int((beats-.25)*4)):
                strike(s,"gut",t+j*.248,pitch(key),v-7-5*(j%2),pan+.015*(j%3))
        t += beats


def arrange(fight):
    trail = list(range(14))
    if fight:
        trail[4:4] = [10,11,8,5]
        trail[14:14] = [2,3]
    s = score("破阵弦" if fight else "风过驼铃",10*len(trail),148 if fight else 97,611+fight,1.48)
    fiddler = player(s,"violin",.21,-3.45,.33,lead=True)
    flute = player(s,"flute",-.245,-1.5,.45)
    bow = player(s,"cellos",.08,-3.1,.51)
    snap = player(s,"cellos_pizz",-.28,-2.7,.35)
    bass = player(s,"bass_pizz",-.08,-.3)
    skin = player(s,"handdrum",.29,5.8,.37)
    ring = player(s,"shaker",.35,-5,.48)
    deep = player(s,"drum",-.03,5 if fight else 2,.59)
    if fight:
        charge = player(s,"violins",-.15,-1.6,.46)
        step = player(s,"cellos_spic",.15,-.7)
        hooves = player(s,"drum_roll",.07,4)
        heel = player(s,"bass",.01,.15)
    for i,n in enumerate(trail):
        c,phrase,air = ROAD[n]
        b,k,m,h = DUST[c]
        t = i*10
        if i in (0,4,8,10,14,18):
            s.mark(t, {0:"驼铃",4:"出城",8:"险坡",10:"回望",14:"疾驰",18:"折返"}[i])
        v = (95,92,89,95,101,94,90,86,81,74,70,79,88,94,95,92,106,102,97,91)[i] if fight else (
            66,60,62,57,58,55,47,48,54,56,72,70,65,57)[i]
        thin = i in ((8,9,10) if fight else (5,6,7))
        stop = n in (3,9,13)
        courses(s,t+.066,phrase,v+7,-.23,n in (0,2,6,7,10,13))
        # Open return strings picked back towards the body.
        for j,off in enumerate([.061,2.52,3.54,5.05,6.58,7.05,8.54,9.57]):
            if thin and j%2 or stop and off>7 or not fight and j in (2,4,7):
                continue
            strike(s,"gut",t+off+.018,(k,m,h,k,m,k,m,h)[j],v-3+j%4,.19)
        if not thin:
            bow.note(t+.06,k,7.7 if stop else 9.6,v-10,shape=[-4,0,-6])
            if n in (2,4,10,12):
                bow.note(t+4.1,m,5.45,v-12,shape=[-8,1,-5])
        if i not in (0,3,6,9,13) or fight and i in (0,6,13):
            sing(fiddler,t+.172,air,v-3,gate=.969)
        elif i>1:
            sing(flute,t+.22,air,v-5)
        if n in (0,5,6,8,10,11):
            flute.note(t+6.69,("F5" if c in ("f","b") else "E5"),2.67,v-10,shape=[-12,1,-3])
        for j,off in enumerate([.04,3.02,5.07,7.03,8.53]):
            if not (thin and j%2 or stop and j>2):
                bass.note(t+off,b,1.04,v-1 if j==0 else v-7)
                if j%2 or fight:
                    snap.note(t+off+.09,m if j%2 else k,.68,v-5)
        if not thin:
            # Dum, tek, ka. Alternate fingers on the rim, open stroke in
            # the centre. Withdrawing offbeats before a cadence lets it breathe.
            for j,off in enumerate([0,1,1.5,2.5,3,4.5,5,6.5,7,8,8.5,9.5]):
                if stop and off>6 or not fight and j in (1,2,5,7,10,11):
                    continue
                open_hit = j in (0,4,6,8)
                key = "A2" if open_hit else ("E4" if j%2 else "B3")
                strike(s,"skin",t+off+.062,key,v+(5 if open_hit else -28),.075 if open_hit else -.305)
            for j,off in enumerate((0,1.5,2,2.5,3.5,4,4.5,5,5.5,6.5,7,8,8.5,9,9.5)):
                if stop and off>6 or not fight and j in (2,4,6,8,12):
                    continue
                skin.note(t+off+.047,41,.33,v+(4 if j in (0,3,7,10) else -9))
                if j in (1,5,9,11,13):
                    ring.note(t+off-.17,82,.32,v-7)
            for off in ([0,3,4.5,5,7,9] if fight else [0,5]):
                if not stop or off<=5:
                    deep.note(t+off+.054,36,1.02,v-2)
        if fight:
            heel.note(t+.038,b,7.06 if stop else 9.21,v-5,shape=[1,-4,-1])
            if not thin:
                for j,off in enumerate([0,.5,1.5,2.5,3,4.5,5,5.5,6.5,7,8.5,9.5]):
                    if not stop or off<7:
                        step.note(t+off+.08,k if j%3!=1 else m,.415,v+(1 if j%3==0 else -7))
                if i in (0,2,4,5,7,11,12,16,17,18):
                    sing(charge,t+.052,air,v-3)
            if stop or i in (5,10):
                hooves.note(t+7.35,36,2.51,v-7,shape=[-8,-5,2])
    return s
