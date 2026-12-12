"""A through-aisle grain hall flanked by two stalls. The wares sit on the
street side of the awnings, where the player's high camera can see them.
"""
from math import cos, sin, pi, tau

from artisan_exchange_goods import Exchange, apron, bolt, cask, catch, fruit, jug, sack
from artisan_exchange_roofs import roof
from artisan_production_roofs import sheet
from artisan_production_yards import block, guild_cloth, spar
from mesh import material, mesh, profile_z, tube


def drape(a,x,y,z,w,colour):
    # Strips share their edge samples across the bowed roof; each scallop is
    # tucked under its edge, not painted on top of it.
    n=5 if a.style not in ("steppe_nomad","meso_sun") else 3
    def point(u,t):
        arc=.176*(1-t) if a.style=="steppe_nomad" else -.046
        return (x+w*(u-.5),y+t*(.28-y),z+.233*t-.086*sin(t*pi)+arc*sin(u*pi))
    for i in range(n):
        fabric=colour if i%2==0 else a.linen
        us=[(i+j*.5)/n for j in range(3)]
        sheet("Canvas on the bias",[[point(u,t*.25) for u in us] for t in range(5)],fabric,.026)
        edge=[point(u,0) for u in us]
        hem=[(p,y-.022,h-.104-.051*(j==1)) for j,(p,v,h) in enumerate(edge)]
        sheet("Scalloped valance",[edge,hem],fabric,.024)
    for side in (-1,1):
        p=x+side*(w/2-.057)
        block("Awning foot",(p,y+.039,.504),(.061,.068,.919),a.oak)
        block("Ball finial",(p,y+.039,z+.012),(.076,.077,.105),a.brass)
        spar((p,y+.039,.701),(p,y+.322,z+.018),a.oak,.044)
        tube("Shelter batten",[point((side+1)/2,t*.25) for t in range(5)],.018,a.dark,sides=5)
    spar((x-w*.49,y+.047,z-.044),(x+w*.49,y+.047,z-.044),a.oak,.041)
    if a.style=="steppe_nomad":
        # Seat the fork under the 26 mm double cloth, including the loss
        # of height where the pole is set back from the scalloped edge.
        for d in (-1,1):
            spar((x+d*.511,y+.047,z-.032),(x,y+.047,z+.112),a.oak,.052)
    if a.style=="east_asia":
        p=x+(-.517 if x<0 else .517)
        profile_z("Ribbed lantern",[(.046,.665),(.085,.696),(.094,.771),
                  (.076,.862),(.036,.88)],a.red,center=(p,y-.069),sides=8,cap=True)
        spar((p,y+.017,.97),(p,y-.069,.85),a.brass,.031)
        block("Fringe",(p,y-.069,.646),(.033,.033,.093),a.brass)


def stall(a,x,y,goods):
    z=.505
    for dx in (-.398,.398):
        for dy in (-.13,.131):
            block("Trestle",(x+dx,y+dy,.269),(.072,.074,.422),a.dark)
    block("Countertop",(x,y,.461),(1.026,.407,.088),a.plank,.008)
    block("Knee panel",(x,y-.098,.277),(.804,.074,.318),a.oak)
    for side in (-1,1):
        spar((x+side*.396,y-.144,.401),(x,y-.144,.155),a.plank,.049)
    if goods=="produce":
        for i,c in enumerate((a.olive,a.red,a.honey)):
            fruit(a,x+(i-1)*.325,y,z,c)
    elif goods=="pottery":
        for i,c in enumerate((a.ceramic,a.clay,a.ceramic)):
            jug(a,x+(i-1)*.316,y,z,.101 if i!=1 else .131,c)
    elif goods=="cloth":
        for i in range(5):
            bolt(a,x+(i-2)*.166,y,z+.079,(a.indigo,a.clay,a.honey,a.ceramic,a.purple)[i])
        for i,c in enumerate((a.red,a.chalk)):
            bolt(a,x-.082+i*.166,y,z+.21,c)
    elif goods=="spices":
        for i,c in enumerate((a.honey,a.red,a.purple)):
            sack(a,x+(i-1)*.304,y,z,.141,True,c)
    elif goods=="catch":
        catch(a,x,y,z)
    elif goods=="copper":
        for i in (-1,0,1):
            p=x+i*.318
            height=.171 if i else .248
            profile_z("Beaten copper basin",[(.098,z-.002),(.14,z+height*.507),
                      (.127,z+height),(.102,z+height),(.088,z+height*.696)],
                      "metal_copper",center=(p,y),sides=10,cap=True)
            tube("Swinging iron handle",[(p+.131*cos(pi*j/6),y,z+height*.76+.184*sin(pi*j/6))
                 for j in range(7)],.013,a.iron,sides=4)
    else:
        raise KeyError(goods)


def arcade(a):
    # Four trusses and two solid rooms separated by an open through lane.
    for side in (-1,1):
        x=side*.746
        block("Ledger office",(x,.879,.588),(.754,.493,1.049),a.wall)
        block("Ashlar sill",(x,.763,.177),(.868,.731,.256),a.foot)
        block("Service hatch",(x,.618,.619),(.565,.064,.468),a.shade)
        block("Counting board",(x,.52,.419),(.67,.29,.061),a.plank)
        for v in (-1,1):
            block("Office shutter",(x+v*.258,.555,.624),(.128,.079,.445),a.oak)
        for u in (.349,1.142):
            p=u*side
            for y in (.281,1.087):
                block("Column shoe",(p,y,.178),(.206,.209,.243),a.foot)
                block("Exchange pier",(p,y,.705),(.141,.152,1.042),a.pier)
                block("Capital",(p,y,1.134),(.219,.196,.138),a.oak)
            spar((p,.271,.841),(p+(.30 if u<1 else -.30)*side,.271,1.201),a.oak,.077)
            spar((p,.279,.811),(p,.565,1.187),a.oak,.072)
        block("Half timber",(x,1.118,.65),(.841,.065,.092),a.dark)
        block("Tie beam",(x*1.502,.688,1.194),(.129,1.073,.127),a.dark)
        for i in (-1,1):
            spar((x+i*.339,1.139,.322),(x,1.139,1.088),a.oak,.067)
    for y in (.26,1.119):
        block("Shop bressummer",(0,y,1.226),(2.558,.167,.153),a.dark)
        block("Upper moulding",(0,y,1.275),(2.607,.193,.057),a.plank)
    if a.style in ("desert_oasis","byzantine_med"):
        from task285_markets import stone_arch
        for side in (-1,1):
            stone_arch("Masonry under the arcade",side*.746,.213,.832,.693,.284,.089,.207,a.stone)
        stone_arch("Central arch",0,.248,.847,.654,.263,.096,.156,a.stone)
    if a.style=="meso_sun":
        for side in (-1,1):
            for y in (.281,1.087):
                for z in (.335,1.059):
                    block("Turquoise pier band",(side*1.142,y,z),(.168,.178,.062),a.ceramic)
    if a.style=="ironforge_guild":
        for side in (-1,1):
            block("Brick arcade pier",(side*1.153,.286,.677),(.241,.225,.899),a.wall)
            for z in (.258,1.138):
                block("Forged collar",(side*1.153,.286,z),(.266,.243,.079),a.iron)


def nomad_hall(a):
    # Two bows support the open, oval felt tent, leaving the front quarter
    # unwrapped. The solid lighting ring is sewn into the ridge.
    felt=material("cloth_felt").copy()
    felt.name="Warm double felt"
    def point(i,r,h):
        t=tau*i/16
        return (r*1.293*cos(t),.671+r*.644*sin(t),h)
    for k in (0,1,2,3,4,5,6,7,8,9,14,15):
        corners = [point(i,r,h) for r in (1,.939)
                   for i,h in ((k,.053),(k+1,.053),(k+1,1.18),(k,1.18))]
        f=[(0,1,2,3),(4,5,6,7)]+[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)]
        mesh("Felt tent side",corners,f,felt)
        for h in (.188,.911):
            spar(point(k,1.013,h),point(k+1,1.013,h),a.clay,.066,.06)
    # The canvas forms a shallow cone over the encircling willow frame.
    levels=((1.039,1.131),(1.061,1.223),(.693,1.445),(.198,1.73))
    ring=[point(i,r,z) for r,z in levels for i in range(16)]
    faces=[(16*j+i,16*j+(i+1)%16,16*j+16+(i+1)%16,16*j+16+i)
           for j in range(3) for i in range(16)]
    mesh("Roof blanket",ring,faces+[tuple(range(16)),tuple(range(48,64))],felt)
    for i in range(16):
        for h,r in ((1.15,1.048),(1.238,1.053)):
            spar(point(i,r,h),point(i+1,r,h),a.red,.044)
        if i%2==0:
            tube("Tension line",[point(i,r,z+.008) for r,z in levels],.018,a.dark,sides=5)
    profile_z("Crown ring",[(.216,1.683),(.223,1.736),(.18,1.809),(.142,1.77)],
              a.oak,center=(0,.671),sides=12,cap=True)
    for side in (-1,1):
        x=side*.368
        block("Lintel support",(x,.21,.657),(.103,.107,1.227),a.oak)
        block("Tent pole",(side*1.296,.28,.637),(.078,.083,1.203),a.oak)
        spar((x,.25,1.188),(.142*side,.648,1.667),a.oak,.066)
    block("Stall bar",(0,.244,1.199),(2.691,.105,.109),a.oak)


def trading_floor(a):
    # Cantilever the trade sign above the central aisle, clear of the shade.
    spar((0,.233,1.209),(0,-.266,1.209),a.oak,.068)
    guild_cloth(a,0,-.229,1.179)
    for side in (-1,1):
        cask(a,side*1.105,-.016,.054,.167)
    cask(a,-.779,-.046,.054,.139)
    sack(a,.758,-.051,.054,.144)


STOCK={
    "west_europe": ("produce","cloth"), "east_asia": ("cloth","pottery"),
    "nordic_viking": ("catch","produce"), "steppe_nomad": ("cloth","spices"),
    "desert_oasis": ("spices","pottery"), "byzantine_med": ("produce","pottery"),
    "meso_sun": ("spices","produce"), "ironforge_guild": ("copper","cloth"),
}


def market(style, footprint, work):
    if tuple(footprint)!=(3,3):
        raise ValueError("Trading hall expects a 3x3 plot")
    a=Exchange(style,work)
    apron(a,3)
    if style=="steppe_nomad":
        nomad_hall(a)
    else:
        arcade(a)
        roof(a,0,.671,1.288,2.726,1.244,.683)
    trading_floor(a)
    for i,side in enumerate((-1,1)):
        x=.829*side
        y=-.939-i*.091
        drape(a,x,y+.343,.977,1.186,a.stripes[i])
        stall(a,x,y,STOCK[style][i])
