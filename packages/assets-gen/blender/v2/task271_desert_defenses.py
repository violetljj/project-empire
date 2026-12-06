"""Frontier palisades, urban walls, lookout stations and larger desert fortifications."""
from math import cos, sin, tau

from mesh import beam, profile_z
from task263_eco import prism
from task271_desert_buildings import portal
from task271_desert_kit import (
    CEDAR, COPPER, EARTH, STONE, WOOD, cap, door, hall, lattice, pennant, plank, rod,
    steps, tower, vault, wall, yard,
)


def stake(x,y,z,height,r):
    profile_z("Hewn upright of split palmwood",[(r,z),(r*.96,z+height*.81),(r*.46,z+height*.93),
              (.004,z+height)],"wood_bark",center=(x,y),sides=7,cap=True)


def palisade_wall(fp,work):
    yard(fp,"terrain_desert_gravel")
    for i in range(9):
        x=(i-4)*.109
        stake(x,.02+.016*(i%2),.066,.81+.08*((i+1)%3),.053)
    for z in (.29,.61):
        rod("Horizontal waling",(-.488,-.045,z),(.488,-.045,z),.028,CEDAR,7)
    for x in (-.29,.31):
        beam("Oblique retaining stub",(x,-.335,.074),(x,-.031,.56),.05,.056,WOOD,bevel=0)
    pennant(work,.15,.018,1.11,.20,.068)


def palisade_gate(fp,work):
    yard(fp)
    for x in (-.418,.418):
        stake(x,.036,.066,1.16,.064)
    rod("Heavy gate lintel",(-.483,.018,1.10),(.483,.018,1.10),.062,CEDAR)
    for side in (-1,1):
        for i in range(4):
            x=side*(.047+i*.081)
            plank("Close-boarded gate leaf",(x,.01,.48),(.075,.074,.78+.05*(3-i)),WOOD)
        beam("Diagonal gate bracing",(side*.056,-.035,.16),(side*.30,-.035,.83),.039,.037,CEDAR,bevel=0)
    pennant(work,-.19,.018,1.30,.23)


def stone_wall(fp,work):
    yard(fp)
    wall("Battered limestone and earth curtain",0,.039,.993,.392,.069,1.07,EARTH,.023)
    wall("Limestone footing",0,.039,.998,.423,.069,.25,STONE,.016)
    cap(0,.039,.995,.413,1.095,STONE)
    for i in range(4):
        x=-.385+i*.255
        prism("Stepped battlement",[(-.088,1.11),(.088,1.11),(.088,1.25),(.045,1.25),(.045,1.30),
              (-.045,1.30),(-.045,1.25),(-.088,1.25)],(x,-.046),(1,0),.205,EARTH)
    for x in (-.34,.34):
        wall("Engaged buttress",x,-.181,.16,.15,.07,.82,EARTH,.020)
    pennant(work,.14,-.163,1.098,.20)


def stone_gate(fp,work):
    yard(fp)
    portal("Tall horseshoe gate",(0,.01),(1,0),.585,.068,.77,.42,1.32,.33)
    for x in (-.401,.401):
        wall("Gate bastion cheek",x,.007,.183,.52,.066,1.46,EARTH,.014)
        cap(x,.007,.192,.53,1.48,STONE)
        for dy in (-.18,.16):
            plank("Gate merlon",(x,dy,1.55),(.15,.12,.12),EARTH)
    for s in (-1,1):
        plank("Open gate leaf drawn against reveal",(s*.254,.146,.52),(.065,.25,.89),WOOD)
    pennant(work,-.13,-.18,1.31,.19)


def outpost(fp,work):
    yard(fp,"terrain_desert_gravel")
    for x in (-.248,.248):
        for y in (-.21,.21):
            beam("Splayed lookout leg",(x*1.39,y*1.42,.067),(x,y,1.13),.060,.063,WOOD,bevel=0)
    for y in (-.20,.20):
        beam("Cross-braced lookout",(-.29,y,.28),(.25,y,.94),.037,.041,CEDAR,bevel=0)
    for i in range(6):
        plank("Observation platform floor",(0,-.25+i*.10,1.07),(.68,.092,.067),CEDAR)
    for x in (-.30,.30):
        rod("Lookout canopy post",(x,.17,1.11),(x,.17,1.65),.027,WOOD,6)
    from task271_desert_buildings import striped_shade
    striped_shade(-.347,.347,-.24,.32,1.53,1.68,5)
    for x in (-.12,.06):
        rod("Lookout ladder stile",(x,-.39,.069),(x,-.22,1.1),.018,CEDAR,6)
    for i in range(7):
        y=-.38+.021*i
        rod("Lookout rung",(-.12,y,.15+i*.14),(.06,y,.15+i*.14),.014,WOOD,5)


def watch_tower(fp,work):
    yard(fp)
    wall("Foot of urban watchtower",0,.03,.71,.71,.067,.23,STONE)
    wall("Earth watch shaft",0,.03,.64,.64,.22,1.61,EARTH,.063)
    door(0,-.29,.068,.24,.52)
    for sx in (-1,1):
        for sy in (-1,1):
            plank("Open watch lantern pier",(sx*.241,.03+sy*.241,1.81),(.10,.10,.40),EARTH)
    cap(0,.03,.69,.69,2.04)
    vault(0,.03,.276,2.064,.230,work,sides=16)
    pennant(work,.07,-.255,1.57,.22)


def field_stakes(fp,work):
    yard(fp,"terrain_desert_gravel")
    # Travel barrier made from windworn stakes. This miniature is visual only.
    for i in range(5):
        x=-.379+i*.182
        a=(x,-.18,.075)
        b=(x+.023,.16,.57+(i%2)*.09)
        rod("Field barrier timber",a,b,.045,WOOD,7)
        rod("Sun-bleached end",(b[0]-.004,b[1]-.019,b[2]-.032),b,.032,CEDAR,6)
    for h,y in ((.23,-.07),(.39,.047)):
        rod("Field barrier rail",(-.47,y,h),(.47,y,h),.033,CEDAR)
    pennant(work,.12,-.064,.78,.18,.07)


def keep_tower(fp,work):
    yard(fp,"terrain_desert_gravel")
    tower(-.07,.10,1.31,1.23,2.86)
    door(-.07,-.513,.27,.46,.86)
    for x in (-.45,.32):
        lattice(x,-.479,1.79,.18,.33)
    steps(-.07,-.71,.64,.41,.32,4)
    for x in (-.53,.39):
        wall("Thickened corner of keep",x,-.44,.21,.25,.067,1.59,EARTH,.029)
    pennant(work,.42,-.447,3.19,.35,.19)


def castle(fp,work):
    yard(fp,"terrain_desert_gravel")
    for sx in (-1,1):
        wall("Kasbah wing curtain",sx*1.72,.10,.30,3.14,.065,1.91,EARTH,.064)
        for y in (-1.31,1.44):
            tower(sx*1.73,y,.84,.78,2.57)
        for i in range(6):
            plank("Wing parapet tooth",(sx*1.72,-.95+i*.40,1.98),(.25,.18,.22),EARTH)
    wall("Rear curtain",0,1.59,3.52,.32,.07,1.98)
    hall(-.12,.58,2.04,1.50,2.28)
    tower(-.09,.62,1.04,.94,3.33,low=2.28)
    vault(-.09,.62,.352,3.28,.32,work)
    for x in (-1.14,1.14):
        wall("Front curtain wing",x,-1.37,.91,.34,.07,1.65)
        for i in (-1,0,1):
            plank("Stepped castle merlon",(x+i*.30,-1.38,1.72),(.18,.24,.25),EARTH)
    portal("Open axial castle gateway",(0,-1.39),(1,0),1.14,.07,1.08,.60,1.89,.45)
    cap(0,-1.39,1.55,.54,1.92,STONE)
    pennant(work,.41,-1.67,2.25,.36)
    steps(0,-1.82,1.18,.45,.18,3)


def stone_bastion(fp,work):
    yard(fp,"terrain_desert_gravel")
    rings=[(.70,.067),(.98,.18),(.91,1.19),(.85,1.32),(.84,1.46)]
    profile_z("Faceted polygonal artillery platform",rings,STONE,center=(0,.04),sides=8,cap=True)
    for i in range(8):
        a=i*tau/8
        dx,dy=cos(a),sin(a)
        wall("Parapet block on firing platform",dx*.75,.04+dy*.75,.28,.27,1.43,1.68,EARTH,.008)
    for x in (-.29,.29):
        plank("Timber display carriage",(x,-.03,1.55),(.081,.72,.113),WOOD)
    rod("Bronze gun casting",(0,-.59,1.76),(0,.19,1.87),.14,COPPER,12)
    steps(.85,-.62,.54,.98,1.29,8)
    pennant(work,-.52,.52,2.05,.37,1.44)
