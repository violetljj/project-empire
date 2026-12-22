"""霜狼 · Two long cries across a ridge, heard close in the second half.

The fifth is a signal, not the tonic. Let the next bow answer below the
horn. Running version has an asymmetric 3+3+2 stroke against the long tune.
"""
from pit import player, score, sing

# footing, slow voice, answering fiddle
RIDGE = [
    ("a", "E4/3.41 _/.59 A3/3", "A4/2.5 E5/.5 D5 C5/2 B4 A4"),
    ("a", "_/.5 G3/2.2 _/.3 A3/4", "G4 A4/2 B4/.5 C5/.5 A4/2.5"),
    ("f", "C4/3.25 _/1.25 A3/2.7", "F4/3 A4 C5/2 A4"),
    ("d", "D3/4.6 A3/1.9", "D5/.7 E5/.3 D5/2 A4/3.3"),
    ("a", "E4/1.5 A4/3 G4 E4/1.75", "C5/2 B4 A4/1.5 E5 D5 C5/.5 B4/.5"),
    ("g", "D4/3 B3/.5 D4/.5 G3/3", "G4/2.5 D5/.5 E5 D5/2 B4"),
    ("e", "B3/2 G3/1.5 B3/.5 E4/2.8", "E5/3.2 D5/.4 B4/.4 G4/3"),
    ("a", "C4/1.5 B3/.5 A3/4.9", "A4/1.5 E4/.5 A4/3 C5/.5 B4/.5 A4"),
    ("c", "G3 C4/2.75 E4/2 G4", "E5/2 G5/.5 A5 C6/2.5 B5"),
    ("g", "D4/1.5 G4/2 D4/.5 B3/3", "B5/.5 A5/.5 G5/1.5 D5/.5 E5 G5/2"),
    ("d", "A3/1.5 D4/.5 F4/2 E4 D4/2", "F5/2 E5/.5 D5/.5 A4 C5/.5 D5/.5 F5/2"),
    ("f", "C4/1.5 A3/.5 C4/4", "C5/2.5 A4/.5 F4/2 C5 A4"),
    ("d", "A3/3.5 _/.5 D4/2 F4", "F4/1.5 A4/.5 D5/1.5 E5/.5 F5/2 A5"),
    ("g", "G3/1.5 B3/.5 D4 E4 D4/3.5", "G5/2 B4/.5 C5/.5 D5/1.5 E5/.5 D5/1.5 B4/.5"),
    ("e", "E4/2 B3 G3/2 E3/2", "E5/1.5 D5/.5 B4/2 G4/1.5 B4/.5 D5"),
    ("a", "A3/3.4 E3/3.6", "E5/.5 D5/.5 C5/1.5 B4/.5 A4/3"),
]
PILLAR = {
    "a": ("A1","A2","E3","A3","E4"),
    "f": ("F1","F2","C3","A3","C4"),
    "g": ("G1","G2","D3","G3","D4"),
    "d": ("D2","D3","A3","D4","F4"),
    "e": ("E2","E3","B3","E4","G4"),
    "c": ("C2","C3","G3","C4","E4"),
}


def arrange(fight):
    arc = list(range(16))
    if fight:
        arc[8:8] = [0,3,2,7,12,5,6,7]
    s = score("长桨破冰" if fight else "雪线传号",len(arc)*8,132 if fight else 87, 540+fight, 2.35)
    cry = player(s,"horn",-.18,2.9,.62,lead=True)
    ridge = player(s,"cellos",.14,.1,.40)
    keel = player(s,"bass",-.025,-1,.35)
    fiddle = player(s,"violin",-.25,-1.8,.26,lead=True)
    echo = player(s,"cello",.28,-2.5,.35)
    sinew = player(s,"harp",.29,-1.3,.34)
    hide = player(s,"drum",.04,5.8 if fight else 3.4,.45)
    if fight:
        rasp = player(s,"cellos_spic",.23,1.5)
        treble = player(s,"violins_spic",-.32,-3)
        wave = player(s,"violins",-.28,-3.2,.49)
        rim = player(s,"handdrum",-.3,3.5)
        foam = player(s,"cymbal_roll",.17,-1,.66)
        thunder = player(s,"drum_roll",.02,4.1,.58)
    for i,n in enumerate(arc):
        t = i*8
        if i % 4 == 0:
            s.mark(t, ("霜原","翻岭","背风","冲滩","劈浪","岸")[i//4])
        c, call, line = RIDGE[n]
        b,k,f,r,g = PILLAR[c]
        v = (93,84,89,94,101,92,96,90,75,79,86,92,98,95,102,92,80,82,86,93,98,104,99,89)[i] if fight else (
            59,48,53,58,43,51,57,63,66,71,74,63,68,73,62,50)[i]
        hushed = i in ((8,9,16,17) if fight else (3,4,5,11))
        # The opening is nearly empty after its first deep stroke.
        if not hushed or i in (8,11):
            keel.note(t+.047,b,7.77 if i%4!=3 else 5.65,v-6,shape=[-3,0,-4])
        ridge.note(t+.153,k,7.53,v-7,shape=[-5,1,-6])
        if n%4 != 3:
            ridge.note(t+1.44,f,5.74,v-8,shape=[-8,0,-6])
        if i in (0,1,2,3,6,7,10,12,13,14,15,18,20,21,22,23):
            sing(cry,t+.09,call,v+3,gate=.972)
        if hushed or n in (5,8,9) or fight and i in (4,7,15,19,21,23):
            sing(fiddle,t+.18,line,v-3,gate=.936)
        if n in (1,3,7,11,14,15) or hushed:
            sing(echo,t+.34,call,v-4,gate=.961,octave=-1)
        elif n%4==0:
            echo.note(t+4.31,f,3.43,v-10,port=-32,scoop=.15)
        if not fight or hushed:
            for j,(off,p) in enumerate(zip((.17,1.53,3.09,4.76,6.06,7.52),(k,f,r,g,f,r))):
                if (i+j)%4!=1 and (not hushed or j in (0,1,3,5)):
                    sinew.note(t+off,p,min(1.62,s.end-t-off),v-5 if j else v)
        if not fight:
            for off in ((.06,4.59) if n%2==0 else (3.08,6.1)):
                if not hushed and n!=15:
                    hide.note(t+off,36,1.37,v+(8 if off<1 else -4))
            continue
        # Oars catch on 1, the second half of 2, and 4. A breath
        # before the rowers reverse sides; fiddles change bow on the offbeat.
        if not hushed:
            for j,off in enumerate([.03,1.56,3.067,4.04,5.57,7.065]):
                if n%4!=3 or j<4:
                    hide.note(t+off,36,.94,v+(3,-9,-6,0,-7,-2)[j])
            for j,off in enumerate([.02,.53,1.04,1.54,2.55,3.04,3.53,4.06,5.04,5.56,6.56,7.09,7.57]):
                if n%4==3 and off>4.5:
                    break
                p = (k,f,k,k,f,r,f,k,r,f,k,k,f)[j]
                strong = j in (0,3,5,7,9,11)
                rasp.note(t+off,p,.456 if strong else .31,v+(7 if strong else -9))
                if j%2==0:
                    rim.note(t+off+.018,41,.27,v-10)
                if not strong and n in (1,2,4,5,6,9,10,12,13,14,15):
                    treble.note(t+off,(g,r,r,g)[j%4],.31,v-10)
            if n in (3,6,9,10,13,14):
                wave.note(t+.33,g,6.87,v-8,shape=[-9,0,-1])
        elif n!=0:
            hide.note(t+.06,36,1.26,v-7)
        if i%4==3 or i in (9,17):
            thunder.note(t+4.35,36,3.59,v-8,shape=[-12,-6,2])
            if i!=23:
                foam.note(t+5.23,49,2.8,v-15,shape=[-8,-3,2])
    return s
