"""Civic, religious and imperial commissions around the oasis."""
from math import cos, pi, sin, tau

from mesh import beam, mesh, plain, profile_z, tube
from task271_desert_buildings import portal
from task271_desert_kit import (
    CEDAR, COPPER, EARTH, LIME, LINEN, STONE, WOOD, cap, door, drum, hall, lattice, pennant,
    plank, rod, shade, sign, steps, vault, wall, warm_lime, windcatch, yard,
)


def minaret(x,y,r,base,top,work):
    h=top-base
    wall("Square minaret foot",x,y,r*2.18,r*2.18,base,base+h*.17,EARTH,r*.10)
    profile_z("Octagonal prayer tower shaft",[(r,base+h*.16),(r*.77,base+h*.76),(r,base+h*.78),
              (r*1.17,base+h*.80),(r*1.17,base+h*.826)],EARTH,center=(x,y),sides=12,cap=True)
    for i in range(6):
        a=tau*i/6
        rod("Open lantern colonette",(x+r*.64*cos(a),y+r*.64*sin(a),base+h*.82),
            (x+r*.64*cos(a),y+r*.64*sin(a),base+h*.919),r*.12,STONE,6)
    profile_z("Lime and copper minaret cap",[(r*.93,base+h*.918),(r*.69,base+h*.954),(.013,top-.045)],
              warm_lime(work),center=(x,y),sides=12,cap=True)
    rod("Needle finial",(x,y,top-.10),(x,y,top+.06),.012,COPPER,6)


def book(x,y,z,width):
    for s in (-1,1):
        prism_points=[(x,y-width*.42,z+.035),(x+s*width*.49,y-width*.42,z+.112),
                      (x+s*width*.49,y+width*.42,z+.112),(x,y+width*.42,z+.035)]
        mesh("Open manuscript leaves",prism_points,[(0,1,2,3)],LINEN)
        beam("Bookrest trestle",(x-s*width*.32,y,z-.13),(x+s*width*.34,y,z+.09),.047,.045,WOOD,bevel=0)


def madrasa_dome(fp,work):
    yard(fp)
    hall(-.21,.50,1.92,1.52,1.44)
    vault(-.21,.50,.738,1.49,.71,work,sides=28)
    drum("Amber glazed girth at dome spring",-.21,.50,.722,1.54,.062,COPPER)
    for px in (-.84,.40):
        lattice(px,-.26,.93,.27,.43)
    # The teaching canopy opens toward the lectern, not an inner worship court.
    shade(.84,-.52,.82,.68,1.00,1.19)
    desk=(-.32,-.67)
    plank("Low public teaching dais",(*desk,.19),(.94,.57,.22),STONE)
    book(*desk,.58,.34)
    for i in range(4):
        plank("Stacked illuminated codex",(.53,-.61,.34+i*.043),(.24,.18,.035),CEDAR if i%2 else LINEN)
    sign(work,-.20,-.288,1.21,.25)


def monastery(fp,work):
    yard(fp,"terrain_sand")
    hall(-.33,.53,1.55,1.05,1.17)
    vault(-.33,.53,.455,1.21,.32,work)
    minaret(.85,.74,.245,.067,2.59,work)
    for x in (-.99,1.02):
        wall("Quiet enclosed prayer courtyard",x,-.32,.13,1.44,.068,.47,EARTH,.014)
    for x in (-.71,.72):
        wall("Front courtyard wing",x,-.98,.61,.13,.067,.45,EARTH,.014)
    drum("Low ablutions basin",-.12,-.41,.25,.069,.23,STONE)
    water=plain("Sheltered courtyard water",(.036,.152,.151),.29)
    drum("Still ablutions water",-.12,-.41,.185,.286,.025,water)
    pennant(work,-.74,.029,1.10,.29)


def university(fp,work):
    yard(fp)
    hall(-.49,.55,1.26,1.04,1.42)
    hall(.64,.62,.89,.87,1.73)
    windcatch(.88,.74,.30,1.75,2.19)
    # The astronomy school's bronze armillary globe can be read above its open terrace.
    drum("Astronomer's roof pedestal",-.48,.51,.18,1.45,.24,STONE)
    for phase in (0,pi*.36,pi*.70):
        points=[]
        for i in range(33):
            a=tau*i/32
            points.append((-.48+.37*cos(a)*cos(phase),.51+.37*cos(a)*sin(phase),1.98+.37*sin(a)))
        tube("Armillary great circle",points,.016,COPPER,sides=6)
    rod("Celestial polar axis",(-.78,.50,1.52),(-.17,.50,2.44),.023,COPPER)
    for px in (-.87,-.25,.41,1.02):
        rod("Arcaded school colonnade",(px,-.55,.07),(px,-.55,.96),.051,STONE)
    cap(.07,-.34,2.09,.63,.99)
    shade(.64,-.74,.89,.49,.78,.95)
    book(-.69,-.80,.40,.30)
    for px in (.38,.88):
        lattice(px,.178,1.20,.22,.33)


def treasury_vault(fp,work):
    yard(fp,"terrain_desert_gravel")
    wall("Double-skinned state strongroom",-.07,.34,1.95,1.58,.068,1.64,STONE,.105)
    cap(-.07,.34,1.86,1.52,1.65)
    vault(-.07,.37,.476,1.69,.21,work)
    door(-.07,-.475,.27,.72,1.06,"metal_iron")
    for x in (-.70,.56):
        wall("Flared vault buttress",x,-.43,.25,.43,.069,1.49,STONE,.048)
    for i in range(3):
        plank("Bronze bands on treasury door",(-.07,-.52,.51+i*.23),(.52,.025,.048),COPPER)
    steps(-.07,-.78,.91,.52,.28,4)
    for x in (-.94,.93):
        drum("Balance court boundary post",x,-.92,.102,.067,.45,STONE)
    pennant(work,.77,-.36,1.63,.35)
    sign(work,-.07,-.454,1.47,.22)


def wonder(fp,work):
    yard(fp,"terrain_sand")
    # A monumental water court on a raised terrace. Four independent lamp towers
    # enclose the copper-spined horizon, around the taller central ivory vault.
    wall("Stepped foundation of the water court",0,.11,5.93,5.41,.067,.32,STONE,.043)
    wall("Caravan terrace",0,.34,5.34,4.49,.31,.53,LIME,.043)
    wall("Central sanctuary stone plinth",0,.80,3.48,2.89,.53,.85,STONE,.054)
    hall(0,.83,3.13,2.55,2.81,low=.85)
    profile_z("Octagonal transition above the main hall",[(1.36,2.82),(1.37,3.07),(1.21,3.35),
              (1.22,3.47)],EARTH,center=(0,.82),sides=8,cap=True)
    vault(0,.82,1.20,3.47,1.28,work,sides=32)
    profile_z("Spine rising over sanctuary",[(.12,4.86),(.083,5.06),(.025,5.34)],
              COPPER,center=(0,.82),sides=10,cap=True)
    for x in (-2.26,2.26):
        for y in (-1.63,2.03):
            minaret(x,y,.34,.53,4.24 if y<0 else 4.51,work)
    for x in (-.96,0,.96):
        portal("Shaded water-court colonnade",(x,-.72),(1,0),.79,.54,1.20,.60,2.02,.30)
    cap(0,-.72,2.91,.44,2.05)
    for x in (-1.73,1.73):
        wall("Colonnade side wing",x,.24,.65,1.96,.53,1.45)
        vault(x,.67,.30,1.49,.23,work,sides=14)
    drum("Broad fountain pool",0,-1.48,.51,.54,.18,STONE)
    water=plain("Imperial pool reflected sky",(.04,.23,.20),.22,.08)
    drum("Imperial courtyard fountain water",0,-1.48,.436,.702,.022,water)
    profile_z("Lobed fountain stand",[(.18,.72),(.086,.90),(.23,.96),(.26,1.015)],
              STONE,center=(0,-1.48),sides=10,cap=True)
    steps(0,-2.55,1.65,.94,.55,6)
    pennant(work,1.84,-1.61,2.23,.57,.53)
    sign(work,0,-.911,1.99,.22)
