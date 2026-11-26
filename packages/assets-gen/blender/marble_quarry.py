"""A stepped working quarry with a raking mineral seam and a timber lifting frame."""

from math import cos, sin
from random import Random

from mathutils import Vector

from hero_ecology import build_ecology


PIGMENTS = {
    'granite': ('77828a', 'granite'), 'shale': ('5f6d75', 'granite'),
    'ash': ('a4aba8', 'stone'), 'marble': ('c5c6ba', 'marble'),
    'calcite': ('d7d4c1', 'marble'), 'crust': ('92947b', 'granite'),
    'heartwood': ('936747', 'wood'), 'cut': ('bf9871', 'endgrain'),
    'hemp': ('c9ac7b', 'rope'), 'iron': ('53616a', 'armour'),
}


def ledge(g, rng, x, y, z, w, d, h, yaw, crown, chip=False):
    # A planar cleavage cuts obliquely across the rough eight-sided block.
    # The same plane intersects every side, so the seam turns the corners.
    outline = [(-.50,-.29),(-.34,-.49),(.21,-.50),(.49,-.34),
               (.48,.22),(.26,.49),(-.31,.47),(-.49,.27)]
    if chip:
        outline = [(-.48,-.32),(.12,-.47),(.52,-.14),(.23,.46),(-.40,.35)]
    shape = [(a*w*rng.uniform(.92,1.07), b*d*rng.uniform(.90,1.09)) for a,b in outline]
    sections = ((0,.81),(.25,1),(1,.71)) if chip else (
        (0,.88),(.15,1),(.47,.98),(.53,.96),(.85,.94),(1,.83))
    rings = []
    for rise, width in sections:
        ring = []
        for a,b in shape:
            u,v = a*width+.022*w*rise, b*width
            tilt = (a*.17+b*.12)*min(2*rise,1)*min(1,h/w*2)
            ring.append((x+cos(yaw)*u-sin(yaw)*v, y+sin(yaw)*u+cos(yaw)*v, z+rise*h+tilt))
        rings.append(ring)
    bands = ('shale',crown) if chip else ('shale','granite','ash',crown,'calcite')
    mats = ['shale']
    for i, band in enumerate(bands):
        mats.extend('ash' if (i==3 and n%3==0) else band for n in range(len(shape)))
    g.rings(rings,mats+[crown])


def derrick(g):
    # Pegged shear legs and their backstay stand free of the face being cut.
    cap = (-.31,-.16,.69)
    feet = [(-.48,-.23,.012),(-.27,.14,.012),(-.07,-.26,.023)]
    for foot in feet:
        g.stick(foot,cap,.057,'heartwood',end_width=.037,n=6)
    g.stick((-.36,-.17,.685),(-.04,-.18,.693),.048,'heartwood',n=6)
    for x in (-.311,-.295,-.072):
        g.stick((x-.006,-.171,.688),(x+.006,-.172,.688),.058,'hemp',n=8)
    # A small stone hangs in a continuous sling; the doubled rope stays legible at 128 px.
    for x in (-.071,-.050):
        g.stick((x,-.18,.695),(x,-.18,.302),.010,'hemp',n=5)
    g.bevel_box(-.061,-.20,.206,.14,.115,.079,'marble',.013)
    for x in (-.114,-.010):
        for y in (-.259,-.141):
            g.stick((-.061,-.18,.306),(x,y,.247),.010,'hemp',n=5)
            g.stick((x,y,.247),(x,y,.206),.010,'hemp',n=5)


def quarry(g):
    rng = Random(9247)
    ledges = [
        (-.17,.18,0,.55,.43,.36,-.21,'ash'),(-.13,.19,.287,.48,.38,.20,-.17,'marble'),
        (.21,.15,0,.57,.46,.42,-.28,'marble'),(.21,.17,.344,.50,.39,.22,-.29,'marble'),
        (.31,-.08,0,.39,.35,.31,-.27,'ash'),(.29,-.07,.238,.35,.30,.104,-.26,'marble'),
        (.18,-.28,0,.39,.25,.18,-.24,'marble'),(-.14,-.07,0,.295,.22,.14,-.21,'crust'),
    ]
    for shelf in ledges:
        ledge(g,rng,*shelf)
    # Loose spalls collect at the foot of the working face, with darker skins on their edges.
    for x,y,w in ((-.40,.30,.16),(-.43,.22,.14),(-.47,.12,.10),(.46,.24,.15),
                  (.50,.12,.12),(.45,-.23,.15),(.36,-.31,.13),(.29,-.38,.11),
                  (.21,-.42,.070),(-.33,-.37,.075),(-.22,-.30,.087),(.08,-.34,.067)):
        ledge(g,rng,x,y,0,w,w*rng.uniform(.59,.87),w*.42,rng.uniform(-1,1),
              rng.choice(('ash','marble','crust')),chip=True)
    derrick(g)
    # Iron wedges and their paired dark cuts line the dressing bench, perpendicular to its grain.
    for i in range(4):
        x,y = .094+i*.059,-.303-i*.011
        z = .18+(x-.18)*.17+(y+.28)*.12
        g.stick((x-.008,y-.014,z+.009),(x+.008,y+.014,z+.010),.010,'shale',n=4)
        g.stick((x,y,z+.003),(x+.004,y+.001,z+.038),.010,'iron',end_width=.022)
    # Squared stock on two skids contrasts with the unworked bedding behind it.
    for x in (-.30,-.14):
        g.stick((x,-.425,.015),(x,-.302,.015),.032,'heartwood',n=6)
    g.bevel_box(-.22,-.36,.032,.225,.096,.073,'marble',.009)
    g.bevel_box(-.23,-.35,.105,.19,.080,.050,'ash',.008)


def build_stone_mine(path):
    colors = {name: data[0] for name,data in PIGMENTS.items()}
    profiles = {name: data[1] for name,data in PIGMENTS.items()}
    build_ecology(path, 'Marble and granite quarry', quarry, 1.16, colors, profiles)
