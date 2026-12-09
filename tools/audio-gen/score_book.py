"""Original state arrangements of the six project-owned civilization motifs.

The A/B/C phrases come from the game's civ-motifs.ts. Each second peace cue has
a separate melody, metre and orchestration. Endings are cadences, not loops.
"""
from dataclasses import dataclass
import math
import random

from score_voices import Ensemble, PLUCKS


@dataclass(frozen=True)
class Band:
    lead:str
    answer:str
    pluck:str
    bass:str
    drum:str
    room:float
    second:tuple
    pulse:tuple
    titles:tuple


BANDS={
    "east_asia":Band("bamboo","pipa","zither","bow","taiko",.77,
        (4,2,1,0,2,4,5,4,2,1,2,0),(0,4,7),
        ("晨钟开坊","檐下听泉","城门夜巡","朱旗出阵","启新章","万市朝晖","雨过空台")),
    "desert_oasis":Band("oud","bamboo","oud","lyre","frame",.69,
        (0,1,2,4,3,2,1,0,-1,0,2,0),(0,3,5,7),
        ("水渠初醒","暮市灯歌","井边的守夜人","商路鸣鼓","新月初升","驼队归城","风埋井栏")),
    "nordic_viking":Band("lur","bow","lyre","bow","hide",.91,
        (0,4,3,2,0,-3,0,1,2,4,0,-3),(0,3,4,6),
        ("松木长厅","峡湾行舟","雾中瞭望","霜岸集盾","立盟石","长厅举杯","灰海送行")),
    "byzantine_med":Band("chant","harp","harp","chant","bronze",1.31,
        (2,3,2,1,0,1,2,4,3,2,1,0),(0,5),
        ("鼓座下的晨祷","金廊回声","守夜晚祷","铜门列阵","荣光临庭","穹顶赞歌","熄灯礼")),
    "meso_sun":Band("marimba","panpipe","marimba","lyre","clay",.70,
        (0,2,4,7,5,4,2,4,1,0,-3,0),(0,3,6),
        ("玉米田上的风","日阶对歌","林影传讯","日轮战舞","朝阳登阶","万阶迎日","西山落照")),
    "ironforge_guild":Band("horn","hammered","lute","bow","anvil",.83,
        (0,0,4,3,2,4,2,0,-2,0,1,0),(0,2.5,4,6.5),
        ("水轮的清晨","工匠晚钟","炉火将熄","军械坊进行曲","行会授印","百炉和鸣","末班炉火")),
}
TRACKS=("peace_1","peace_2","tension_1","battle_1","age_up_1","victory_1","defeat_1")
STYLES={"east_asia":"玄曜皇朝","desert_oasis":"新月商邦","nordic_viking":"霜狼公国",
        "byzantine_med":"紫宸拜占庭","meso_sun":"曦阳神国","ironforge_guild":"赤铁工坊邦"}

# Written endings, not a common fanfare transposed six times. The short first
# cell is also quoted at the end of a longer procession or mourning song.
# (age call, age response, victory heads, mourning heads, victory rhythm, mourning rhythm)
CADENCES={
    "east_asia":(((.1,0,.8),(1.1,2,.6),(2,4,.8),(3.15,5,3.7)),((.12,7,4.0),(4.8,4,2.6)),
        (0,4,2,5,4,7,9,7),(5,4,2,4,1,0,2,0),((.12,0,2.6),(3.25,2,1.4),(5.2,4,2.15)),((.10,0,4.1),(5.4,-2,1.8))),
    "desert_oasis":(((0,0,.87),(1.4,1,.44),(2.07,2,1.63),(4.1,3,.66),(5.05,4,2.15)),((0,5,1.54),(2.02,4,1.35),(4.1,7,3.3)),
        (0,2,3,2,5,4,3,7),(4,3,2,1,2,1,-1,0),((0,0,1.6),(2.3,-1,.68),(3.56,1,1.65),(6,2,1.5)),((.2,0,2.7),(3.51,1,.61),(4.6,-1,2.65))),
    "nordic_viking":(((.16,-3,3.1),(3.73,0,3.25)),((.05,4,3.65),(4.1,7,3.34)),
        (-3,0,4,0,2,4,7,4),(4,0,2,-3,0,-4,-3,0),((0,0,3.32),(4.16,4,3.09)),((.3,0,5.6),)),
    "byzantine_med":(((.28,2,2.35),(2.92,1,1.28),(4.73,2,2.21)),((.15,4,3.75),(4.19,2,1.28),(5.82,0,1.80)),
        (2,2,3,4,2,1,4,2),(3,2,1,2,0,1,-1,0),((.21,0,2.16),(2.76,1,1.45),(4.66,0,3.05)),((.28,0,3.62),(4.37,-1,2.86))),
    "meso_sun":(((0,0,.85),(1.52,4,.80),(3.05,2,.77),(4.52,4,.81),(6,7,1.34)),((0,5,1.06),(1.93,4,1.55),(4,7,2.73)),
        (0,4,2,7,5,4,7,9),(5,2,4,0,2,-3,1,0),((0,0,.89),(1.53,2,.82),(3.04,4,.91),(4.56,2,.74),(6.04,4,1.41)),((0,0,1.61),(3.1,-2,1.64),(6,-3,1.41))),
    "ironforge_guild":(((.03,0,1.36),(2.54,0,.75),(4,4,1.39),(6.55,3,.79)),((.10,4,2.62),(3.6,7,3.54)),
        (0,0,4,3,4,2,0,7),(4,2,0,0,-3,-2,-4,0),((.08,0,1.54),(2.56,0,1.18),(4.08,4,1.53),(6.54,2,1.0)),((.17,0,2.51),(3.73,0,1.69),(6.25,-3,1.34))),
}

def pitch(motif,degree):
    steps=motif["steps"]
    octave,letter=divmod(degree,7)
    index=(0,1,2,2,3,4,4)[letter] if len(steps)==5 else letter
    return motif["root"]+12*octave+steps[index]


def arrangement(style,track,motif,seed):
    idx=TRACKS.index(track)
    state=track.rsplit("_",1)[0]
    band=BANDS[style]
    # First peace cue uses the actual project's A/B/C metre; the second is
    # a compound-time answering song rather than the first cue in another key.
    beats=6 if idx==1 else 8
    pace=(.99,.95,1.08,1.28,1.12,.96,.81)[idx]*motif["bpm"]
    step=30/pace
    bar=step*beats
    if state=="age_up":
        bars=2
    else:
        seconds=(126,130,70,72,0,28,29)[idx]
        bars=max(4,round(seconds/bar/2)*2)
    loop=idx<4
    duration=bars*bar if loop else bars*bar+(1.08 if idx==4 else 1.74)
    if idx==4:
        duration=min(8,max(5.5,duration))
        bar=(duration-1.05)/2
        step=bar/beats
    bandstand=Ensemble(duration,loop)
    rand=random.Random(seed)
    modes=motif["theme"],motif["development"],motif["interlude"]
    low_lead=-12 if band.lead in ("horn","lur") else 0

    def play(instrument,degree,at,sustain,gain,pan,octaves=0):
        midi=pitch(motif,degree)+12*octaves
        if instrument in PLUCKS or instrument in ("marimba","bell","bronze"):
            sustain+=min(.70,sustain*.65+.28)
        bandstand.note(instrument,midi,at,sustain,gain,pan,rand.randrange(3))

    def beat(kind,at,heavy,gain):
        note=46 if heavy else 53
        if kind in ("anvil","bronze"):
            note=63 if heavy else 69
        bandstand.note(kind,note,at,.64 if heavy else .42,gain,-.20 if heavy else .36,rand.randrange(3))

    if not loop:
        # State-specific through-composed arcs: an immediate announcement,
        # a procession with a tonic arrival, or a falling line that never swells.
        call,response,procession,lament,v_rhythm,d_rhythm=CADENCES[style]
        for b in range(bars):
            t=b*bar
            end=b==bars-1
            swell=math.sin(math.pi*b/max(1,bars-1))
            if idx==4:
                notes=call if b==0 else response
                root=0 if b else -3
            elif idx==5:
                root=(0,3,-3,4)[b%4] if not end else 0
                head=procession[b%len(procession)]
                notes=[(a,head+interval,l) for a,interval,l in v_rhythm] if not end else response
            else:
                root=(0,-2,-3,-4)[b%4] if not end else 0
                head=lament[b%len(lament)]
                notes=[(a,head+interval,l) for a,interval,l in d_rhythm] if not end else ((.16,0,6.9),)
            lead=band.lead if idx!=6 or band.lead not in ("lur","horn") else "bow"
            for a,deg,l in notes:
                play(lead,deg,t+a*step,step*l,.20+.055*swell,-.08,low_lead//12)
            play(band.bass,root,t+.031,bar*.91,.085,-.40,-1)
            for j,n in enumerate((root,root+4,root+7) if idx!=6 else (root,root+4)):
                play(band.pluck,n,t+(.32+j*.72)*step,step*2.25,.075,.38)
            if idx!=6 and not end:
                beat(band.drum,t+.035,b%2==0,.062+.03*swell)
            if end and idx!=6:
                bell="bell" if style in ("byzantine_med","ironforge_guild") else band.pluck
                play(bell,7,t+.14,step*5.1,.11,.31)
        return bandstand,band.room,track

    for b in range(bars):
        t=b*bar
        block=b//4
        if idx==0:
            # Different phrase shapes are allowed to breathe; the ensemble
            # thins back down before the start of the next real loop.
            section=(0,0,1,2,0,1,1,2)[block%8]
        elif idx==1:
            section=(2,0,2,1)[block%4]
        elif idx==2:
            section=(2,1,0,1)[block%4]
        else:
            section=(0,1,1,0,2,1)[block%6]
        phrase=modes[section]
        written=phrase[b%len(phrase)]
        root=written["root"]
        turn=b/max(1,bars-1)
        lift=.79+.19*math.sin(math.pi*turn)
        light=section==2 and idx==0
        if idx==1:
            k=(b*3+(block//4))%len(band.second)
            root=(0,-3,3,0,-2,4,-3,0)[b%8]
            d=[band.second[(k+j)%len(band.second)] for j in range(3)]
            line=[(.05,d[0],1.73),(2.13,d[1],.85),(3.47,d[2],2.10)]
            if b%4==3: line=[(.1,d[0],3.7),(5,d[2],.68)]
        elif idx==2:
            head=band.second[(b+block)%len(band.second)]
            # A held reciting tone and offbeat answer; reserve the full
            # melody for battle. Do not run an unbroken lead over every bar.
            line=[(1.1,head,2.8),(5.6,head-1,1.35)] if b%4 in (1,2) else [(4.1,head,2.1)] if b%4==3 else []
        else:
            line=written["notes"]
            if idx==3 and section!=2 and not line:
                line=[(0,root,1.5),(3,root+4,1.4),(6,root+2,1.5)]
        for j,(a,degree,l) in enumerate(line):
            ins=band.answer if idx==1 and b%8<5 else band.lead
            if idx==0 and b%8 in (5,6):
                ins=band.answer
            if idx==3 and j>1 and style=="east_asia":
                ins="pipa"
            octave=low_lead//12 if ins==band.lead else 0
            gain=(.19,.196,.146,.245)[idx]*lift*(.79 if light else 1)
            stretch=.88 if idx==3 else .96
            play(ins,degree,t+(a+.029*math.sin(b*1.7+j))*step+.011,
                 max(.105,l*step*stretch),gain*rand.uniform(.88,1.07),-.09 if ins==band.lead else .15,octave)
            if style=="desert_oasis" and b%3==1 and j==0 and l>1.5:
                play("oud",degree+1,t+(a+.17)*step,.092,.072,-.13)
            if style=="byzantine_med" and idx in (0,3) and l>=2.5 and not light:
                play("chant",degree-3,t+(a+.16)*step,l*step*.79,.076,-.41)
        if not light or b%2==0:
            sustain=bar*(.67 if idx==3 else .91)
            play(band.bass,root,t+.021,sustain,(.062,.058,.102,.095)[idx],-.37,-1 if band.bass=="chant" else -2)
        # Each region uses its own pulse interlace, not a copied drum track.
        pattern=band.pulse
        pluckslots=(.25,2.53,4.05) if idx==1 else (0.08,2.11,4.02,6.18)
        if idx==2:
            pluckslots=(.16,2.78,4.12,7.04)
        if light: pluckslots=pluckslots[:2]
        for j,s in enumerate(pluckslots):
            if s>=beats or (idx==0 and (b+j)%5==0):
                continue
            degree=root+(0,4,2,4)[(j+b//2)%4]
            play(band.pluck,degree,t+s*step,step*(1.16 if idx==3 else 1.67),
                 (.085,.076,.093,.108)[idx]*lift,.36,-1 if idx in (2,3) else 0)
        if idx==3 and b%4 in (1,3):
            play(band.answer,root+4,t+4.5*step,step*2.1,.109,.43)
        if idx==1 and b%4==2:
            play(band.answer if b%8>=5 else band.lead,root+4,t+4.61*step,step*1.10,.085,-.32)
        if idx==0:
            pattern=pattern[:1] if b%4==0 and not light else ()
        elif idx==1:
            pattern=(0,3) if b%4 in (1,2) else ()
        elif idx==2:
            pattern=pattern[:2] if b%4!=3 else pattern
        for j,s in enumerate(pattern):
            if s>=beats: continue
            strong=j==0
            if band.drum in ("bronze","anvil"):
                if idx in (2,3):
                    beat("hide",t+s*step+.009,strong,.087 if strong else .055)
                if idx<2 or b%2==0 or strong:
                    beat(band.drum,t+s*step+.037,strong,.053 if idx<2 else .067)
            else:
                beat(band.drum,t+s*step+.014,strong,(.049,.053,.084,.128)[idx]*(1 if strong else .65))
        if idx==3 and b%4==3:
            beat(band.drum,t+7.45*step,False,.075)
        if style=="meso_sun" and idx in (2,3) and b%2==0:
            beat("grain",t+1.49*step,False,.045)
    return bandstand,band.room,track
