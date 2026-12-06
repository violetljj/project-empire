"""Xuanyao ward threshold and a commoner's tile house. The street faces -Y."""

from math import pi, sin

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, tube
from task241.identity_centers_forms import gable, hip_roof


TILE = "tile_blue_gray"
EARTH = "earth_rammed"
STONE = "stone_ashlar"
LIME = "plaster_lime"
WOOD = "wood_old_planks"


def lacquer():
    # Linear tones: an earthier red on pillars than bright imperial vermilion.
    return plain("Weathered oxblood lacquer", (.33, .094, .052), .70)


def block(name, xyz, size, surface):
    return box(name, xyz, size, surface, bevel=0)


def post(x, y, bottom, top, radius, finish):
    profile_z("Splayed stone post shoe",
              [(radius*1.34, bottom), (radius*1.34, bottom+.056),
               (radius*1.15, bottom+.092), (radius*1.07, bottom+.14)],
              STONE, center=(x, y), sides=10, cap=True)
    profile_z("Lacquer on tapered timber",
              [(radius, bottom+.132), (radius, bottom+.26), (radius*.85, top)],
              finish, center=(x, y), sides=12, cap=True)


def bracket(x, y, z, outward, paint):
    """Two shoulders, then alternating cantilevers to the eave purlin."""
    block("Tou bearing block", (x, y, z), (.24, .23, .12), WOOD)
    for level, reach in enumerate((.19, .34)):
        foot = z+.042+.105*level
        for sign in (-1, 1):
            beam("Paired rising bracket arm", (x+sign*.04, y, foot),
                 (x+sign*reach, y, foot+.105), .072, .075, paint, bevel=0)
        block("Projecting eaves cantilever", (x, y+outward*(.07+.056*level), foot+.09),
              (.118, .31+.105*level, .091), paint)


def end_tiles(center, width, depth, eave, flare, count):
    """Baked tile field covers the planes; these are only the projecting pan ends."""
    cx, cy = center
    for side in (-1, 1):
        for i in range(count):
            u = (i+.5)/count-.5
            x = cx+width*u
            # Match the hip shell's upswept end bays.
            lift = flare*max(0, (abs(u)-.2)/.3)
            y = cy+side*depth*.505
            tube("Half-round drip tile under the eave",
                 [(x,y-side*.060,eave+lift+.013),(x,y+side*.018,eave+lift-.018)],
                 .027, TILE, sides=6)


def flag(work, x, y, z, w, h, support, foot=None):
    """The small woven selvedges are gold, even when the field changes team."""
    banner("east_asia", work, (x,y,z), w, h, support=support, floor=foot)
    width, height = 1.18*w, 1.22*h
    gold = plain("Old gold cotton selvedge", (.51,.322,.119), .89)
    for edge in (.04,.94):
        verts = []
        for v in (.01, .99):
            for u in (edge, edge+.018):
                wave = width*(.079*sin(pi*u)+.027*sin(3*pi*u))*(1.1-v)
                notch = (1-abs(2*u-1))*(1-v)*height*.16
                verts.append((x+(u-.5)*width,y+wave-.005,z-height*(1-v)+notch))
        mesh("Woven ochre edge", verts, [(0,1,3,2)], gold)


def ward_gate(footprint, work):
    """A through gate, not a solid gatehouse. The 4×2 envelope is art, not collision."""
    paint = lacquer()
    half = footprint[0]/2
    foundation("Worn flush stone threshold", footprint, .058, STONE)
    for side in (-1, 1):
        # Battered earth cheeks end at the adjoining ward wall, not at the road centre.
        center = side*(half+.81)/2
        span = half-.81
        block("Splayed masonry cheek footing", (center,0,.173), (span,.98,.23), STONE)
        block("Thin rubble damp course", (center,0,.325), (span-.04,.89,.085), STONE)
        block("Compacted ward wall", (center,0,.775), (span-.11,.77,.82), EARTH)
        block("Lime wash along wall top", (center,0,1.186), (span-.10,.81,.075), LIME)
        gable("Low tiled coping over joined ward wall", (center,0),
              span-.016,.99,1.196,.235,TILE)
        for y in (-.36,.36):
            block("Dressed corner quoin", (side*.90,y,.74), (.17,.18,.92), STONE)

        # Both doors are folded back against the jambs; the centre remains open through the depth.
        block("Open oak door leaf", (side*.794,.035,.875), (.074,1.05,1.45), WOOD)
        for z in (.35,.86,1.43):
            block("Strap across folded door", (side*.747,.045,z), (.030,.99,.057), paint)
        for y in (-.58,.58):
            x = side*.91
            post(x,y,.057,2.018,.126,paint)
            bracket(x,y,1.826,1 if y>0 else -1,paint)
        block("Deep transverse side tie", (side*.91,0,1.89), (.17,1.32,.19), paint)
        flag(work, side*1.425,-.69,1.63,.56,.81,WOOD,foot=.061)

    for y in (-.58,.58):
        block("Broad load-bearing lintel", (0,y,1.88), (2.17,.20,.23), paint)
        block("Dark keyed lintel below blue tiles", (0,y,2.152), (2.67,.16,.103), WOOD)
        for x in (-.53,0,.53):
            block("Intermediate eave bearing", (x,y,2.045), (.16,.24,.105), paint)
    block("Portal coffer beneath the roof", (0,0,2.183), (2.54,1.32,.105), WOOD)
    roof_w, roof_d, base, rise = 2.99, 1.85, 2.202, .624
    hip_roof("Swept hip over the axial gateway", (0,0), roof_w,roof_d,base,rise,
             TILE,flare=.183,ridge=.43)
    end_tiles((0,0),roof_w,roof_d,base,.183,17)
    tube("Mortared dark ridge with returned ends",
         [(-.82,0,2.982),(-.76,0,2.876),(-.61,0,2.856),
          (.61,0,2.856),(.76,0,2.876),(.82,0,2.982)], .060, TILE, sides=8)
    block("Gate plaque in old wood", (0,-.690,1.921), (.60,.063,.187), WOOD)
    for x in (-.226,0,.226):
        block("Three gilt rail pins on the plaque", (x,-.726,1.917),
              (.030,.010,.047), plain("Aged brass joinery", (.45,.27,.092),.52,.47))


def lattice(x, y, sill, width, height, side=False):
    """A deep dark window with a returned reveal and a few stout mullions."""
    def piece(name, u, z, w, depth, h, mat, offset=0):
        if side:
            block(name,(x+offset,y+u,z),(depth,w,h),mat)
        else:
            block(name,(x+u,y-offset,z),(w,depth,h),mat)
    piece("Shadow in window reveal",0,sill+height/2,width,.038,height,WOOD)
    paper = plain("Amber oiled window paper",(.46,.35,.215),.87)
    piece("Oiled paper behind lattice",0,sill+height/2,width-.059,.026,height-.064,paper,.020)
    for u in (-.5,-.17,.17,.5):
        piece("Oiled lattice uprights",u*(width-.023),sill+height/2,.024,.042,height,WOOD,.040)
    for v in (0,.55,1):
        piece("Lattice transom",0,sill+v*height,width+.026,.043,.026,WOOD,.041)


def domestic_roof(cx, cy):
    # Leave air under the bargeboards: the plaster gable is set back from the tile overhang.
    vertices = []
    profile = ((-.745,0),(-.358,.259),(0,.448),(.358,.259),(.745,0))
    for x,lift in ((-.879,.045),(-.635,0),(.14,-.025),(.671,0),(.879,.032)):
        top = [(cx+x,cy+dy,.882+z+(1-abs(dy)/.745)*lift) for dy,z in profile]
        vertices.extend(top+[(vx,vy,vz-.038) for vx,vy,vz in reversed(top)])
    sides = 2*len(profile)
    faces = [tuple(range(sides))[::-1],tuple(range(4*sides,5*sides))]
    for band in range(4):
        for j in range(sides):
            k = (j+1)%sides
            faces.append((band*sides+j,band*sides+k,(band+1)*sides+k,(band+1)*sides+j))
    mesh("Layered fired tile above the plaster gable",vertices,faces,TILE)

    for side in (-1,1):
        x = cx+side*.703
        end = [(x,cy+dy,z) for dy,z in ((-.485,.886),(-.485,1.026),(0,1.306),(.485,1.026),(.485,.886))]
        inner = [(vx-side*.043,vy,vz) for vx,vy,vz in end]
        faces = [tuple(range(5)),tuple(range(5,10))[::-1]]
        faces.extend((j,(j+1)%5,(j+1)%5+5,j+5) for j in range(5))
        mesh("Recessed limewashed gable end",end+inner,faces,LIME)
        block("Gable king stud", (x+side*.023,cy,1.069),(.050,.053,.361),WOOD)
        for sign in (-1,1):
            beam("End truss strut", (x+side*.025,cy+.437*sign,.906),
                 (x+side*.025,cy+.136*sign,1.184),.036,.042,WOOD,bevel=0)


def house(footprint, work):
    """A shallow common dwelling and daily work yard, lower than the ceremonial gate."""
    paint = lacquer()
    foundation("Tamped two-tile house lot",footprint,.052,EARTH)
    cx,cy = -.055,.245
    block("Fieldstone domestic sill", (cx,cy,.132), (1.49,1.11,.18), STONE)
    block("Limewashed infill between wood frames", (cx,cy,.558), (1.415,.97,.704), LIME)
    for x in (-.741,.006,.635):
        for y in (-.247,.729):
            block("Painted half-timber upright", (x,y,.562), (.064,.071,.711), paint)
    for z in (.30,.862):
        block("Continuous front rail", (cx,-.265,z), (1.461,.061,.061), WOOD)
        block("Continuous end rail", (.660,cy,z), (.055,1.00,.061), WOOD)
    # Give the front two bays different use: a deep double door and a lattice window.
    block("Shadow inside door frame",(.294,-.277,.490),(.476,.077,.577),WOOD)
    block("Inset two-leaf front door",(.294,-.315,.477),(.390,.049,.484),paint)
    block("Door meeting stile",(.294,-.346,.480),(.018,.017,.490),WOOD)
    block("Dark worn door lintel",(.294,-.333,.782),(.518,.103,.069),WOOD)
    lattice(-.370,-.272,.447,.487,.29)
    lattice(.664,.31,.444,.508,.28,side=True)
    for x in (-.704,.633):
        post(x,-.453,.051,.874,.05,paint)
    block("Veranda sill", (cx,-.365,.136), (1.442,.356,.122), STONE)
    block("Sunken threshold step", (.287,-.579,.090), (.64,.18,.070), STONE)
    domestic_roof(cx,cy)
    tube("Capped ridge of the two-room house",
         [(-.941,cy,1.389),(-.83,cy,1.373),(-.28,cy,1.358),
          (.39,cy,1.356),(.745,cy,1.363),(.827,cy,1.375)], .044,TILE,sides=8)
    for side in (-1,1):
        x = cx+side*.859
        for fy in (-1,1):
            beam("Dark bargeboard returns", (x,cy+fy*.724,.89),(x,cy,1.34),
                 .049,.062,WOOD,bevel=0)
    for x in (-.780,-.589,-.394,-.198,.001,.194,.391,.584,.722):
        tube("Domestic eave drip", [(x,-.463,.901),(x,-.519,.871)], .022,TILE,sides=6)

    beam("Oak cleat for the street-facing house standard",(.635,-.394,.883),
         (.635,-.624,.913),.050,.057,WOOD,bevel=0)
    flag(work,.546,-.626,.889,.408,.438,WOOD)
    # Door court: a stepped route to the street, a storage crock, and a split firewood stack.
    for x,y,w in ((.317,-.747,.415),(.268,-.897,.45)):
        block("Old lane paving", (x,y,.063), (w,.128,.027), STONE)
    for x,y,scale in ((.734,-.502,1.),(.808,-.714,.68)):
        rings=[(.078,.055),(.106,.097),(.120,.186),(.096,.259),(.066,.277),(.074,.296),(.059,.306)]
        profile_z("Covered grain crock", [(r*scale,.052+(z-.052)*scale) for r,z in rings],
                  EARTH,center=(x,y),sides=12,cap=True)
        profile_z("Inset crock lid",[(.059*scale,.052+.253*scale),(.049*scale,.052+.265*scale)],
                  WOOD,center=(x,y),sides=10,cap=True)
    for i in range(4):
        x=-.777+.064*i
        beam("Split fuel billet under the eave",(x,-.85,.107),(x+.009,-.65,.118),.059,.065,WOOD,bevel=0)
    beam("Top course of split firewood",(-.733,-.856,.157),(-.73,-.65,.160),.068,.069,WOOD,bevel=0)
