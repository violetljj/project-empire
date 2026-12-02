"""Aegis village: masonry mass, slate roofs and exposed oak joinery."""

from math import cos, pi, sin

import bpy
from mathutils import Matrix

from building_fittings import banner, foundation, team_cloth
from mesh import beam, box, plain, profile_z
from west_europe import SLATE, STONE, WALL, WOOD, gable, post, roof, voussoir_arch
from west_roofs import shingle_slope, thatched_gable

STYLE = "west_europe"


def hall(w, d, h, *, center=(0,0), rise=.68, lower=0, masonry=False, roof_cover=SLATE):
    x,y = center
    plinth = lower+.18
    box("Rubble lower wall", (x,y,lower+.12),(w+.06,d+.04,.24),"stone_rough",bevel=.024)
    box("Ashlar infill" if masonry else "Lime infill", (x,y,plinth+h/2),(w,d,h),
        STONE if masonry else WALL,bevel=.019)
    eaves = plinth+h
    for side in (-1,1):
        end = y+side*d/2
        gable(x,end,eaves,w,rise)
        box("Oak sill beam",(x,end,plinth+.08),(w,.112,.106),WOOD)
        for off in (-.44,.44):
            post(x+w*off,end,plinth,eaves,max(.085,w*.066))
        if not masonry:
            beam("Oak strut", (x-w*.44,end-.04,eaves-.09),(x-w*.18,end-.04,plinth+.21),.077,.072,WOOD)
    if roof_cover == SLATE:
        roof(x,y,eaves,w+.19,d+.25,rise,rafters=4)
    else:
        cottage_roof(x,y,eaves,w,d+.25,rise,roof_cover)
    return y-d/2,eaves


def threshold(x, y, bottom, height, width, *, arch=False):
    box("Split plank door",(x,y,bottom+height/2),(width,.051,height),WOOD,bevel=.007)
    for off in (-1,1):
        box("Entrance jamb",(x+off*width*.53,y-.025,bottom+height/2),(.067,.088,height),STONE)
    box("Smooth worn doorstep",(x,y-.125,bottom-.017),(width+.13,.23,.085),STONE,bevel=.014)
    if arch:
        voussoir_arch(x,y-.018,bottom+height,width*.50,.09,.12,count=7)
    else:
        box("Oak headpiece",(x,y-.031,bottom+height),(width+.21,.133,.102),WOOD)


def cottage_roof(x, y, eaves, wall_width, depth, rise, cover):
    width = wall_width + .23
    if cover == "wood_shingles":
        # Continue the gable pitch through the overhang so the decking sits on the wall.
        roof_rise = rise * width / wall_width
        roof_eaves = eaves + rise - roof_rise - .018
        for side in (-1, 1):
            shingle_slope((x + side * width / 2, y, roof_eaves + .055), (x, y, roof_eaves + roof_rise + .055),
                          depth, courses=7)
        beam("Mortised shingle ridge", (x,y-depth*.51,roof_eaves+roof_rise+.083),
             (x,y+depth*.51,roof_eaves+roof_rise+.083), .124,.081,WOOD,bevel=.016)
    else:
        thatched_gable(x, y, eaves, width, depth, rise)
    for side in (-1, 1):
        beam("Oak plate under the weatherboard", (x+side*width*.425,y-depth*.46,eaves-.011),
             (x+side*width*.425,y+depth*.46,eaves-.011), .087,.126,WOOD)


def shuttered_window(x, y, z):
    shutter = plain("Oiled oak of the cottage shutters", (.202,.105,.044), .83)
    for i in range(3):
        box("Riven shutter board", (x+(i-1)*.076,y,z), (.074,.044,.270), shutter, bevel=.007)
    for sign in (-1,1):
        box("Oak window jamb", (x+sign*.143,y-.014,z), (.067,.080,.32), WOOD)
    box("Oak shutter cross rail", (x,y-.027,z-.051), (.223,.023,.035), WOOD, bevel=.003)
    box("Oak window head", (x,y-.014,z+.157), (.348,.081,.075), WOOD)
    box("Light stone drip sill", (x,y-.030,z-.151), (.363,.126,.073), STONE)


def house(w, d, decals, *, variant=""):
    before = set(bpy.context.scene.objects)
    sx,sy,height,rise,chimney,cover,yaw = {
        "": (.72,.72,.79,.76,(.43,.32),"thatch_straw",0),
        "v2": (.61,.75,.83,.66,(-.38,-.25),"wood_shingles",pi/2),
        "v3": (.77,.61,.91,.64,(.49,.24),"thatch_straw",0),
    }[variant]
    y,z = hall(sx*w,sy*d,height,rise=rise,center=(0,.038),lower=.08,roof_cover=cover)
    threshold(-.28 if variant != "v3" else .14,y-.036,.15,.63,.40)
    shuttered_window(.34 if variant != "v3" else -.42,y-.04,.65)
    cx,cy=chimney
    top=z+rise-(.096 if variant=="v3" else .04)
    box("Weathered stone chimney",(cx,cy,(.86+top)/2),(.24,.24,top-.86),STONE,bevel=.021)
    box("Chimney cap",(cx,cy,top+.03),(.30,.30,.08),STONE,bevel=.012)
    if variant=="v3":
        timber_canopy(-.46,.72,.69,.44,.91,rise=-.16,courses=4)
    banner(STYLE,decals,(-.25,y-.185,z+.09),.46,.62)
    if yaw:
        rotate=Matrix.Rotation(yaw,4,"Z")
        for obj in set(bpy.context.scene.objects)-before:
            obj.matrix_world=rotate@obj.matrix_world


def open_shed(x, y, width, depth, top, *, surface=SLATE):
    for sign in (-1,1):
        for xy in (x-width*.46,x+width*.46):
            post(xy,y+sign*depth*.43,.09,top,.094)
    beam("Deep eaves lintel",(x-width/2,y-depth*.45,top),(x+width/2,y-depth*.45,top),.105,.099,WOOD)
    for i in range(6):
        end = x+width*((i+.5)/6-.5)
        beam("Rafter tails",(end,y-depth*.48,top+.019),(end,y+depth*.46,top+.34),.048,.060,WOOD)
    edge = (y-depth/2,top+.1)
    rear = (y+depth/2,top+.45)
    for i in range(5):
        end = x+width*((i+.5)/5-.5)
        beam("Overlapping pitched covering",(end,*edge),(end,*rear),width/5+.014,.071,surface,bevel=.014)


def barracks(w, d, decals):
    y,z = hall(w*.84,d*.55,.94,rise=.58,center=(0,.28),lower=.11,masonry=True)
    open_shed(0,y-.30,w*.87,.58,1.13)
    threshold(-.69,y-.07,.20,.73,.46,arch=True)
    threshold(.65,y-.07,.20,.73,.46,arch=True)
    for i in range(5):
        x = -.26+i*.12
        beam("Ash haft in the weapons rack",(x,y-.12,.24),(x+.035,y-.18,1.09),.031,.028,"wood_planed",bevel=.004)
    beam("Weapon rack crossbar",(-.31,y-.10,.58),(.32,y-.10,.58),.053,.053,WOOD)
    banner(STYLE,decals,(0,y-.69,1.32),.59,.63)


def timber_canopy(x, y, width, depth, top, *, rise, courses):
    front, rear = y-depth/2, y+depth/2
    for t in (.09,.91):
        support_y = front+t*depth
        rail_z = top+t*rise
        for sign in (-1,1):
            support_x = x+sign*width*.423
            post(support_x,support_y,.09,rail_z+.013,.105)
            beam("Pegged knee brace", (support_x,support_y,rail_z-.22),
                 (support_x-sign*width*.16,support_y,rail_z), .053,.065,WOOD)
        beam("Through-tenoned eaves rail", (x-width*.462,support_y,rail_z),
             (x+width*.462,support_y,rail_z), .112,.102,WOOD)
    for i in range(6):
        px = x+width*((i+.5)/6-.5)
        beam("Rafter under continuous roof deck", (px,front,top+.061),
             (px,rear,top+rise+.061), .048,.078,WOOD)
    shingle_slope((x,front,top+.152), (x,rear,top+rise+.152), width,courses=courses)


def lumber_camp(w, d, decals):
    timber_canopy(.035,.31,w*.87,d*.57,1.09,rise=.31,courses=6)
    for row in range(2):
        for i in range(4-row):
            x=-.60+i*.22+row*.09
            beam("Crosscut oak stock",(x,-.64,.21+row*.19),(x,.47,.21+row*.19),.193,.193,"wood_bark",bevel=.027)
    for x in (-.62,.62):
        beam("Sawhorse braces",(x,-.77,.14),(x,-.47,.68),.066,.081,WOOD)
    beam("Felled rail on the sawbuck",(-.72,-.60,.71),(.68,-.60,.64),.096,.112,"wood_planed")
    banner(STYLE,decals,(.36,-.29,1.30),.51,.57)


def mining_camp(w, d, decals):
    open_shed(.20,.25,w*.63,d*.51,1.18)
    for i in range(3):
        x=-.58+i*.36
        box("Recovering ore bin",(x,-.53,.23),(.32,.57,.29),WOOD,bevel=.028)
        box("Irregular ore heap",(x+.05,-.56,.39),(.25,.38,.13),"stone_rough",bevel=.041)
    beam("Trestled ore chute",(-.44,.59,.76),(-.60,-.33,.41),.23,.07,"wood_planed",bevel=.016)
    for x in (-.28,.48):
        box("Squared trestle base",(x,.63,.17),(.27,.32,.27),STONE,bevel=.017)
    banner(STYLE,decals,(-.62,.02,1.55),.43,.57,floor=.09)


def mill(w, d, decals):
    radius = .39*w
    profile_z("Tapered lime and rubble mill",[(radius,.09),(radius*.94,.55),(radius*.77,1.65),(radius*.76,2.04)],
              WALL,center=(0,.15),sides=16,cap=True)
    profile_z("Conical shingle mill cap",[(radius*.86,1.94),(radius*.83,2.02),(.14,2.65),(.03,2.70)],
              "wood_shingles",center=(0,.15),sides=20,cap=True)
    y = .15-radius
    threshold(0,y-.03,.14,.65,.40,arch=True)
    z = 1.79
    for i in range(4):
        angle = (i+.27)*pi/2
        direction = (sin(angle),cos(angle))
        outside = .83
        x1,z1 = direction[0]*outside,z+direction[1]*outside
        beam("Oak mill sail stock",(0,y-.18,z),(x1,y-.18,z1),.065,.062,WOOD)
        ox,oz=direction[1]*.16,-direction[0]*.16
        beam("Linen sail with tied leading edge",(direction[0]*.32+ox/2,y-.192,z+direction[1]*.32+oz/2),
             (x1+ox/2,y-.192,z1+oz/2),.145,.029,"cloth_linen",bevel=.009)
    banner(STYLE,decals,(.49,y-.17,1.24),.45,.60,floor=.08)


def watch_tower(w, d, decals):
    box("Tapered tower base",(0,0,.17),(w*.91,d*.91,.27),"stone_rough",bevel=.026)
    box("Ashlar arrow tower",(0,0,.965),(w*.69,d*.69,1.60),STONE,bevel=.024)
    for z in (.94,1.38):
        box("Deep arrow slot",(0,-d*.35,z),(.052,.026,.26),plain("Unlit tower slit",(.04,.035,.03)),bevel=.011)
    box("Cantilevered oak fighting gallery",(0,0,1.79),(w*.91,d*.91,.16),WOOD,bevel=.019)
    for x in (-.365,.365):
        for y in (-.365,.365):
            post(x,y,1.83,2.47,.077)
    roof(0,0,2.41,w*.88,d*.87,.54,rafters=3)
    banner(STYLE,decals,(0,-.388,2.36),.44,.72)


def market(w, d, decals):
    for x,y,sz in ((-.74,.34,.88),(.73,.39,.92),(.26,-.77,.65)):
        open_shed(x,y,sz+.26,.92,1.28,surface="cloth_linen")
        box("Oak merchant counter",(x,y-.29,.67),(sz,.34,.12),WOOD,bevel=.018)
        for i in range(3):
            box("Stacked trade goods",(x+(i-1)*sz*.28,y-.27,.81),(.20,.24,.19),
                ('thatch_straw','wood_planed','cloth_wool')[i],bevel=.035)
    box("Square market paving strip",(0,0,.077),(w*.32,d*.95,.077),"stone_river",bevel=.019)
    banner(STYLE,decals,(-.75,-.24,1.42),.57,.65)


def stable(w, d, decals):
    y,z = hall(w*.79,d*.68,.87,rise=.74,center=(0,.28),lower=.08)
    for x in (-.79,0,.79):
        threshold(x,y-.038,.17,.68,.49,arch=True)
        box("Feeding trough",(x,y-.44,.295),(.49,.29,.25),WOOD,bevel=.012)
        box("Uneven hay fill",(x,y-.43,.427),(.43,.24,.077),"thatch_straw",bevel=.03)
    banner(STYLE,decals,(0,y-.15,z+.15),.53,.64)


def stone_wall(w, d, decals, *, flagged=True):
    box("Battered masonry core",(0,0,.52),(w,d*.59,.99),STONE,bevel=.03)
    box("Rain-shedding wall coping",(0,0,1.045),(w,d*.66,.16),"stone_limestone",bevel=.024)
    for x in (-.34,.34):
        box("Square merlon",(x,-.16,1.215),(.28,.292,.26),STONE,bevel=.022)
    if flagged:
        banner(STYLE,decals,(0,-.332,1.09),.34,.48)
    else:
        for sign in (-1,1):
            box("Masonry owner tab",(0,sign*d*.295,.79),(.20,.029,.15),team_cloth(),bevel=.011)


def stone_gate(w, d, decals):
    for x in (-.406,.406):
        box("Gate impost piers",(x,0,.54),(.185,d*.79,.98),STONE,bevel=.021)
        box("Oak hinge group",(x,-.15,.42),(.102,.21,.68),WOOD)
    voussoir_arch(0,0,1.03,.35,.14,d*.66,count=11)
    box("Parapet over gateway",(0,0,1.54),(w,d*.79,.15),STONE,bevel=.02)
    for sign in (-1,1):
        for i in range(3):
            x=sign*(.065+i*.11)
            box("Split gateway door plank",(x,-.055,.55),(.115,.062,.91),WOOD,bevel=.006)
        beam("Gate cross brace",(sign*.055,-.10,.25),(sign*.348,-.10,.97),.054,.058,WOOD)
    banner(STYLE,decals,(0,-.407,1.67),.40,.53)


def build(logical, footprint, decals, **options):
    foundation("Grounded lot rubble",footprint,.09,"stone_rough")
    globals()[logical](*footprint,decals,**options)
