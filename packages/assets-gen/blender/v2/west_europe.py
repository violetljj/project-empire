"""The Aegis town center and its reusable stone, timber and slate modules."""

from math import atan2, cos, hypot, pi, sin

from mathutils import Quaternion

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, trim_uv

STONE = "stone_ashlar"
WOOD = "wood_old_planks"
SLATE = "tile_slate"
WALL = "plaster_lime"


def roof(x, y, z, span, depth, rise, *, rafters=7):
    half = span/2
    length = hypot(half, rise)
    angle = atan2(rise, half)
    for sign in (-1, 1):
        rotation = Quaternion((0,1,0), sign*angle)
        box("Split slate roof slope", (x+sign*half/2,y,z+rise/2), (length+.04,depth,.105),
            SLATE, bevel=.023, rotation=rotation)
        for side in (-1, 1):
            beam("Deep oak verge", (x,y+side*(depth/2+.015),z+rise),
                 (x+sign*half,y+side*(depth/2+.015),z), .092,.080,WOOD)
        for i in range(rafters):
            rafter_y = y + depth * ((i+.5)/rafters-.5)
            beam("Exposed oak rafter tail", (x+sign*(half-.17),rafter_y,z+.08),
                 (x+sign*(half+.025),rafter_y,z-.045), .065,.071,WOOD)
    box("Raised slate ridge", (x,y,z+rise+.035), (.104,depth+.042,.085), SLATE, bevel=.028)


def gable(x, y, z, width, rise):
    a, b = x-width/2, x+width/2
    vertices = [(p, y+d, h) for d in (-.041,.041) for p,h in ((a,z),(b,z),(x,z+rise))]
    faces = [(0,2,1),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)]
    mesh("Plaster gable infill", vertices, faces, WALL, bevel=.007)
    for p in (a,b):
        beam("Raking oak gable frame", (p,y-.055,z),(x,y-.055,z+rise), .088,.076,WOOD)
    beam("King post", (x,y-.063,z-.022),(x,y-.063,z+rise-.018), .096,.087,WOOD)
    box("Continuous tie beam", (x,y-.065,z+.020), (width+.035,.11,.106), WOOD)


def voussoir_arch(x, y, spring, radius, wall, thickness, *, count=9, surface=STONE):
    outer = radius + wall
    for i in range(count):
        a, b = pi*i/count+.009, pi*(i+1)/count-.009
        corners = [(x+r*cos(theta), spring+r*sin(theta)) for theta,r in
                   ((a,radius),(a,outer),(b,outer),(b,radius))]
        verts = [(px,y+d,pz) for d in (-thickness/2,thickness/2) for px,pz in corners]
        faces = [(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
        mesh("Beveled stone voussoir", verts, faces, surface, bevel=.009)


def post(x, y, lower, upper, width=.12):
    box("Stone pier", (x,y,lower+.088),(width+.08,width+.07,.176),STONE,bevel=.014)
    box("Oak post", (x,y,(lower+.176+upper)/2),(width,width,upper-lower-.176),WOOD)


def window(x, y, z, width=.29):
    recess = plain("Dark leaded glass", (.078,.053,.030), .46, .08)
    box("Recessed lancet glazing", (x,y,z),(width,.035,.35),recess,bevel=.008)
    box("Stone window sill", (x,y-.022,z-.203),(width+.14,.128,.076),STONE)
    for offset in (-width*.55,width*.55):
        box("Dressed stone jamb", (x+offset,y-.025,z),(.073,.099,.361),STONE)
    voussoir_arch(x,y-.03,z+.16,width*.43,.057,.096,count=5)
    box("Oak center mullion", (x,y-.047,z),(.033,.052,.35),WOOD,bevel=.005)


def bell_tower(x,y):
    width=.90
    box("Tall ashlar bell tower shaft", (x,y,2.24),(width,width,1.56),STONE,bevel=.034)
    box("Tower projecting stone stringcourse", (x,y,2.915),(1.02,1.02,.13),STONE,bevel=.023)
    box("Belfry gallery floor", (x,y,3.02),(1.02,1.02,.10),WOOD)
    for dx in (-.386,.386):
        for dy in (-.386,.386):
            box("Thick belfry pier", (x+dx,y+dy,3.35),(.20,.20,.67),STONE,bevel=.018)
    for side in (-1,1):
        voussoir_arch(x,y+side*.394,3.37,.255,.127,.18,count=7)
        box("Ashlar belfry lintel band", (x,y+side*.382,3.705),(.98,.184,.094),STONE)
    bell = [(r,z) for r,z in ((.194,3.14),(.192,3.164),(.155,3.22),(.117,3.37),(.080,3.43),(.052,3.45))]
    profile_z("Cast bronze bell",bell,"metal_copper",center=(x,y),sides=20,cap=True)
    beam("Bell oak yoke", (x-.38,y,3.49),(x+.38,y,3.49), .095,.10,WOOD)
    roof(x,y,3.75,1.12,1.11,.58)
    beam("Iron finial", (x,y,4.31),(x,y,4.52),.039,.039,"metal_iron",bevel=.006)


def town_center(footprint, age, decals):
    foundation("Grounded rubble foundation", footprint, .178, "stone_rough")
    box("Dressed plinth", (0,.16,.285),(3.37,2.83,.295),STONE,bevel=.023)
    box("Limewash upper civic hall", (0,.13,1.175),(3.22,2.56,1.55),WALL,bevel=.022)
    box("Side wing ashlar courses", (.33,.15,.51),(2.68,2.62,.36),STONE,bevel=.017)
    box("Oak wraparound wall plate", (0,.13,1.797),(3.29,2.65,.205),WOOD)
    for x in (-1.51,-.83,0,.83,1.51):
        post(x,-1.173,.27,1.84)
    for x in (-.81,.81):
        gable(x,-1.215,1.90,1.47,.81)
        gable(x,1.454,1.90,1.47,.81)
        roof(x,.13,1.866,1.75,3.01,.90,rafters=4 if age=="castle" else 7)
        x2=x+.37
        beam("Wind brace", (x-.37,-1.196,1.70),(x2,-1.196,.77), .092,.096,WOOD)
        window(x,-1.215,1.30)

    for side in (-1,1):
        for y in (-.57,.57,1.34):
            post(side*1.57,y,.37,1.78,.109)
        for y in (-.02,.87):
            beam("Side wall braces", (side*1.59,y-.29,.74),(side*1.59,y+.30,1.67), .084,.077,WOOD)

    porch_y=-1.521
    for x in (-1.28,-.43,.43,1.28):
        box("Open arcade pier", (x,porch_y,.65),(.18,.24,.943),STONE,bevel=.019)
        box("Arcade pier capital", (x,porch_y,1.111),(.229,.30,.095),STONE,bevel=.014)
    for x in (-.855,0,.855):
        voussoir_arch(x,porch_y,1.108,.322,.117,.22)
    box("Arcade long cornice", (0,porch_y,1.610),(2.89,.382,.165),STONE,bevel=.020)
    face_y = porch_y-.194
    facing = mesh("Baked dentil facing",
                  [(-1.425,face_y,1.534),(1.425,face_y,1.534),
                   (1.425,face_y,1.685),(-1.425,face_y,1.685)],[(0,1,2,3)],"west_europe")
    trim_uv(facing,"west_europe","eave_stone_dentil")
    beam("Entrance dark oak lintel", (-1.36,porch_y+.081,1.60),(1.36,porch_y+.081,1.60),.094,.089,WOOD)
    for i in range(3):
        box("Worn entrance step", (0,-1.72+i*.092,.051+i*.065),(1.72,.26,.101),STONE,bevel=.012)
    box("Planked entry doors", (0,-1.185,.792),(.62,.074,.99),WOOD)
    for z in (.54,1.04):
        box("Old iron hinge strap", (0,-1.229,z),(.51,.023,.048),"metal_iron",bevel=.004)
    bell_tower(.822,.652)
    banner("west_europe",decals,(.822,.105,3.66),.54,.84,support=WOOD)
    if age in ("feudal", "castle"):
        for x in (-1.22,1.22):
            box("Guildhall entrance quoin", (x,-1.53,.75),(.35,.42,1.15),STONE,bevel=.021)
        banner("west_europe",decals,(-.81,-1.369,2.42),.59,.74,support=WOOD)
        box("Copper bell canopy ridge", (.822,.652,4.31),(.19,1.22,.11),"metal_copper",bevel=.021)
    if age == "castle":
        for x in (-1.40,1.40):
            box("Stone stair turret", (x,1.12,1.355),(.67,.74,2.36),STONE,bevel=.035)
            box("Raised corbel band", (x,1.12,2.55),(.78,.84,.18),STONE,bevel=.021)
            roof(x,1.12,2.66,.78,.85,.50,rafters=2)
