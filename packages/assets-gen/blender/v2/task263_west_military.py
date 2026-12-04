"""Aegis castle-age military workshops, order buildings and riding grounds."""

from math import cos, pi, sin, tau

from building_fittings import banner, team_cloth
from mesh import beam, box, mesh, plain, tube
from task263_castle import arch_barrel, crenels, stone_courses
from west_europe import SLATE, STONE, WALL, WOOD, roof, voussoir_arch
from west_roofs import shingle_slope

LIME = "stone_limestone"
IRON = "metal_iron"


def timber(name, a, b, width, depth=None, surface=WOOD):
    return beam(name, a, b, width, depth if depth is not None else width, surface, bevel=0)


def block(name, center, size, surface):
    return box(name, center, size, surface, bevel=0)


def yard(footprint, surface):
    # The irregular rim sinks to the terrain; extreme points retain the data footprint.
    outline = ((-.91,-.86),(-.59,-.97),(-.10,-1),(.46,-.94),(.86,-.87),
               (.97,-.52),(1,-.13),(.92,.34),(.94,.68),(.75,.93),
               (.19,1),(-.35,.94),(-.83,.91),(-.98,.55),(-1,.08),(-.96,-.34))
    half_x, half_y = footprint[0]/2, footprint[1]/2
    n = len(outline)
    verts = [(x*half_x*scale,y*half_y*scale,z) for scale,z in ((1,0),(.91,.061),(.79,.092))
             for x,y in outline]
    faces = [tuple(reversed(range(n))), tuple(range(2*n,3*n))]
    for row in (0,n):
        faces.extend((row+i,row+(i+1)%n,row+(i+1)%n+n,row+i+n) for i in range(n))
    mesh("Feathered margin of trampled court", verts, faces, surface)


def wheel(x, y, height, radius, *, spokes=8):
    """Open oak wheel facing the front of the carpenter's shop."""
    n = 24
    rings = [(radius, -.05), (radius, .05), (radius*.78, .05), (radius*.78, -.05)]
    vertices = [(x+r*cos(tau*i/n), y+off, height+r*sin(tau*i/n))
                for r,off in rings for i in range(n)]
    faces = [(j*n+i,j*n+(i+1)%n,(j+1)%4*n+(i+1)%n,(j+1)%4*n+i)
             for j in range(4) for i in range(n)]
    mesh("Felloes of the open wheel", vertices, faces, "wood_planed")
    for i in range(spokes//2):
        dx, dz = radius*.86*cos(pi*i/(spokes//2)), radius*.86*sin(pi*i/(spokes//2))
        timber("Spoke through the hub", (x-dx,y,height-dz), (x+dx,y,height+dz), .056)
    timber("Projected stub axle", (x,y-.11,height), (x,y+.16,height), .14)


def siege_workshop(footprint, review):
    yard(footprint, "earth_rammed")
    # The open side lets the winding wheel, overhead timber and carriage be seen as a group.
    for x in (-1.08,.22):
        for y in (-.04,1.05):
            top = 1.54 if x < 0 else 1.29
            block("Rubble shoe under the shed post", (x,y,.20), (.25,.26,.27), STONE)
            timber("Mortised roof post", (x,y,.27), (x,y,top), .12)
            timber("Knee brace under purlin", (x,y,top-.29),
                   (x,y+(.26 if y<.5 else -.26),top), .07)
        timber("Purlin visible below shingles", (x,-.17,top), (x,1.18,top), .105,.10)
    shingle_slope((-1.28,.51,1.72),(.39,.51,1.40),1.62,courses=6)
    block("Stone back of the carpentry shed", (-.44,1.08,.64), (1.48,.17,1.09), STONE)
    for dx in (-.93,-.71,-.48):
        timber("Stock on the sledge", (dx,-.65,.21), (dx,.62,.21), .17,.15,"wood_planed")
    for x in (.54,1.09):
        timber("Inclined leg of shear gantry",(x,-.04,.11),(.81,.04,2.22),.12)
        timber("Rear leg of shear gantry",(x,.80,.11),(.81,.46,2.15),.123)
        timber("Sill across gantry feet",(x,-.16,.16),(x,.97,.16),.16)
    timber("Projecting lifting baulk",(.81,.95,2.27),(.81,-.88,2.35),.15,.18)
    timber("Diagonal strut below overhang",(.81,.02,1.59),(.81,-.56,2.28),.10)
    wheel(.81,-.03,1.08,.46)
    rope = "cloth_linen"
    tube("Hanging hemp loop",[(.76,-.70,2.27),(.76,-.70,.80),(.81,-.72,.68),
                              (.90,-.72,.76),(.89,-.70,2.27)], .021,rope,sides=6)
    # A half-built cart body under the hook and a spare wheel in the open front bay.
    for x in (.58,1.01):
        timber("Chassis over low trestles",(x,-1.16,.34),(x,-.26,.34),.10,.13)
        block("Low carpenter's trestle",(x,-.97,.21),(.18,.17,.24),WOOD)
    for y in (-1.01,-.69,-.37):
        block("Oak carriage cross bearer",(.80,y,.41),(.63,.10,.085),"wood_planed")
    wheel(-.62,-.40,.42,.33,spokes=6)
    banner("west_europe",review,(-.78,-.20,1.45),.41,.51)


def pavilion_roof(x, y, width, depth, floor, rise, surface=SLATE):
    rings = [(width,depth,floor-.055,.025), (width,depth,floor,.025)]
    for fraction in (.25,.48,.70,.90,1):
        for lip in ((.018,0), (0,.018)) if fraction < 1 else ((0,0),):
            span = 1-.94*fraction+lip[0]
            rings.append((width*span,depth*span,floor+rise*fraction+lip[1],.012))
    stone_courses("Course-lapped pavilion covering",x,y,rings,surface)


def keep_tower(footprint, review):
    yard(footprint,"stone_rough")
    stone_courses("Battered heel of the signal keep",0,.04,
                  [(1.48,1.48,.07,.18),(1.47,1.47,.39,.18),(1.15,1.15,.93,.10)],"stone_rough")
    stone_courses("Tall ashlar shaft",0,.04,
                  [(1.15,1.15,.88,.10),(1.11,1.11,2.38,.07)],STONE)
    for z in (1.00,1.96):
        stone_courses("Chamfered drip moulding",0,.04,
                      [(1.13,1.13,z,.08),(1.22,1.22,z+.05,.09),(1.19,1.19,z+.10,.09)],LIME)
    unlit = plain("Unlit deep arrow loop",(.041,.034,.026),.91)
    for a in (-.28,.28):
        block("Tall stepped embrasure",(a,-.526,1.59),(.077,.032,.41),unlit)
        block("Cross-shaped side light",(.569,.04+a,1.65),(.030,.089,.36),unlit)
        block("Horizontal sightline",(.571,.04+a,1.68),(.030,.20,.066),unlit)
    for s in (-1,1):
        for a in (-.40,.40):
            timber("Projecting oak corbel",(a,s*.54+.04,2.05),(a,s*.76+.04,2.41),.105)
            timber("Return corbel",(s*.54,.04+a,2.05),(s*.76,.04+a,2.41),.105)
        block("Deep front and back skirt",(0,.04+s*.69,2.54),(1.50,.105,.31),WOOD)
        block("Deep side skirt",(s*.69,.04,2.54),(.105,1.50,.31),WOOD)
        for a in (-.66,0,.66):
            timber("Exposed hoarding stile",(a,.04+s*.69,2.64),(a,.04+s*.69,3.11),.090)
        timber("Intermediate side stile",(s*.69,.04,2.64),(s*.69,.04,3.11),.09)
    block("Floor in the open fighting gallery",(0,.04,2.44),(1.50,1.50,.12),WOOD)
    pavilion_roof(0,.04,1.67,1.67,3.09,.60)
    timber("Iron weather spike",(0,.04,3.64),(0,.04,3.85),.033,surface=IRON)
    banner("west_europe",review,(0,-.76,2.61),.46,.63)


def panel(name, shape, x, y, depth, surface):
    """Closed panel parallel to a gable, with an outlined rather than painted profile."""
    n = len(shape)
    verts = [(x+dx,y+off,z) for off in (-depth/2,depth/2) for dx,z in shape]
    faces = [tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    return mesh(name,verts,faces,surface)


def octagonal_course(name, x, y, rings, surface):
    verts = [(x+rx*cos(tau*(i+.5)/8),y+ry*sin(tau*(i+.5)/8),z)
             for rx,ry,z in rings for i in range(8)]
    faces = [tuple(reversed(range(8))),tuple(range(len(verts)-8,len(verts)))]
    for row in range(0,len(verts)-8,8):
        faces.extend((row+i,row+(i+1)%8,row+(i+1)%8+8,row+i+8) for i in range(8))
    mesh(name,verts,faces,surface)


def chapter_house(footprint, review):
    yard(footprint,"earth_rammed")
    x,y = -.23,.40
    octagonal_course("Octagonal stone bench and raised meeting floor",x,y,
                     [(1.22,1.07,.08),(1.22,1.07,.37),(1.13,.98,.46)],STONE)
    octagonal_course("Limewashed council chamber",x,y,[(1.11,.96,.42),(1.11,.96,1.59)],WALL)
    for z in (.49,1.52):
        octagonal_course("Oak ring beam",x,y,[(1.15,1.00,z),(1.15,1.00,z+.105)],WOOD)
    for i in range(8):
        angle = tau*(i+.5)/8
        px,py = x+1.11*cos(angle),y+.96*sin(angle)
        timber("Carved post at the chamber corner",(px,py,.42),(px,py,1.66),.092)
    glass = plain("Smoky leaded window",(.072,.079,.067),.59)
    for angle in (0,pi/2,pi):
        dx,dy = cos(angle),sin(angle)
        px,py = x+dx*1.11*.93,y+dy*.96*.93
        across = (-dy,dx)
        for off in (-.15,.15):
            wx,wy = px+off*across[0],py+off*across[1]
            timber("Leaded light between the bays",(wx,wy,.86),(wx,wy,1.34),.165,.17,glass)
        timber("Sill of the paired chapter windows",(px-.33*across[0],py-.33*across[1],.81),
               (px+.33*across[0],py+.33*across[1],.81),.10,.11,LIME)
    octagonal_course("Eight steep slate hips of the chapter chamber",x,y,
                     [(1.28,1.10,1.59),(1.28,1.10,1.67),(.95,.82,1.94),
                      (.97,.84,1.95),(.63,.55,2.24),(.65,.56,2.25),(.13,.12,2.72)],SLATE)
    octagonal_course("Copper vent cap on the meeting room",x,y,
                     [(.15,.13,2.70),(.14,.13,2.82),(.17,.15,2.84),(.023,.023,3.05)],"metal_copper")
    # Low open porch for dismounting, with a timber screen, hitch rail and basalt mounting block.
    f = y-.96*.924
    block("Oak threshold", (x,f-.04,.80), (.55,.11,.69),WOOD)
    for dx in (-.49,.49):
        timber("Officer's porch column",(x+dx,-1.04,.12),(x+dx,-1.04,1.25),.106)
        timber("Porch brace",(x+dx,-1.04,.94),(x+dx*.60,-1.04,1.25),.078)
    timber("Porch cross beam",(x-.60,-1.04,1.28),(x+.60,-1.04,1.28),.12)
    shingle_slope((x,-1.15,1.32),(x,-.39,1.70),1.32,courses=4)
    for i in range(3):
        block("Stone riser at the porch", (x,-1.31+i*.14,.14+i*.075),(.81,.21,.12),LIME)
    for v in (-.81,.05):
        timber("Hitching post",(.94,v,.10),(.94,v,.74),.10)
    timber("Hitch rail",(.94,-.91,.61),(.94,.16,.61),.086)
    block("Worn mounting stone",(1.12,-.35,.23),(.37,.38,.28),STONE)
    banner("west_europe",review,(x+.25,-1.13,1.27),.36,.48)


def jousting_arena(footprint, review):
    yard(footprint,"earth_rammed")
    # Long open lists in front, raised timber grandstand along the far side.
    for y in (-1.12,-.22):
        for x in (-1.19,0,1.19):
            timber("Shaped oak rail standard",(x,y,.09),(x,y,.55),.086)
        timber("Rounded barrier of the lists",(-1.26,y,.47),(1.26,y,.47),.082,.088)
    for x in (-1.14,1.14):
        for y in (.39,1.18):
            top = 1.65 if y < .5 else 1.91
            timber("Grandstand canopy upright",(x,y,.09),(x,y,top),.12)
            timber("Angled bracket below the canopy",(x,y,top-.28),
                   (x+(.29 if x<0 else -.29),y,top),.07)
    for i in range(3):
        y,z = .43+i*.23,.28+i*.20
        block("Tread of the timber viewing gallery",(0,y,z),(2.26,.30,.087),"wood_planed")
        for x in (-.96,.02,.96):
            block("Supports below tiered seating",(x,y,z/2),(.095,.15,z-.04),WOOD)
    timber("Tournament dais front beam",(-1.25,.38,1.67),(1.25,.38,1.67),.11)
    # A curved fabric awning with scalloped valance and two dyed gores.
    xs = (-1.29,-1.05,-.79,-.53,-.26,0,.26,.53,.79,1.05,1.29)
    for i,(a,b) in enumerate(zip(xs,xs[1:])):
        surface = team_cloth() if i in (2,7) else "cloth_linen"
        verts = []
        for x in (a,(a+b)/2,b):
            dip = -.037 if a < x < b else 0
            verts.extend(((x,.25,1.58+dip),(x,.25,1.72),(x,.50,1.82+dip),
                          (x,.78,1.94+dip),(x,1.03,2.05+dip),(x,1.32,2.13)))
        faces = [(j*6+k,j*6+k+1,(j+1)*6+k+1,(j+1)*6+k) for j in range(2) for k in range(5)]
        mesh("Scalloped striped cloth stretched across the stands",verts,faces,surface)
    for x in (-1.13,1.13):
        timber("Rear awning rail",(x,1.18,1.87),(x,1.32,2.13),.078)
    # Judging pennon breaks the edge of the awning; the second hangs over the entry rail.
    banner("west_europe",review,(.89,.31,2.43),.30,.46,floor=.10)
    banner("west_europe",review,(-.92,-1.15,1.08),.32,.46,floor=.09)
    for x in (-.88,.88):
        block("Ends of the riding track",(x,-.68,.103),(.47,.33,.042),"terrain_talus")


def stepped_gable(x, y):
    widths = (1.09,.90,.71,.52,.33,.14)
    levels = (3.01,3.29,3.59,3.91,4.22,4.52)
    left = [(-widths[0],2.75)]
    for i,(w,z) in enumerate(zip(widths,levels)):
        if i:
            left.append((-w,levels[i-1]))
        left.append((-w,z))
    panel("Stepped ashlar gable of the military college",left+[(-u,v) for u,v in reversed(left)],
          x,y,.18,STONE)
    for i,(w,z) in enumerate(zip(widths,levels)):
        end = widths[i+1] if i+1 < len(widths) else 0
        for sign in (-1,1):
            block("Weathered stone cap upon gable step",(x+sign*(w+end)/2,y,z+.04),
                  (w-end+.04,.24,.081),LIME)


def lion_shield(x, y, z):
    def placed(outline):
        return [(a,b+z) for a,b in outline]
    shape = ((-.35,.39),(-.31,-.09),(-.20,-.30),(0,-.48),(.20,-.30),(.31,-.09),(.35,.39))
    panel("Oak escutcheon above the college portal",placed(shape),x,y,.088,WOOD)
    panel("Team livery of the great shield",placed([(a*.89,b*.88) for a,b in shape]),
          x,y-.048,.028,team_cloth())
    # A cast, frontal lion mask with fur scallops and a projecting muzzle.
    mane = ((-.21,.17),(-.20,.28),(-.11,.25),(0,.28),(.11,.25),(.20,.28),
            (.21,.17),(.24,.10),(.17,-.08),(.11,-.065),(0,-.23),(-.11,-.065),(-.17,-.08),(-.24,.10))
    bronze = "metal_copper"
    panel("Hammered bronze mane of the college lion",placed(mane),x,y-.078,.040,bronze)
    panel("Brow and cheeks of the lion",
          placed(((-.15,.13),(0,.19),(.15,.13),(.10,-.027),(0,-.095),(-.10,-.027))),
          x,y-.12,.050,LIME)
    panel("Projecting muzzle of the lion",placed(((-.075,.05),(.075,.05),(.056,-.06),(0,-.115),(-.056,-.06))),
          x,y-.152,.030,bronze)


def landmark_castle_mil(footprint, review):
    yard(footprint,"stone_rough")
    x,y = 0,.36
    front,back = -.51,1.22
    stone_courses("Plinth of the officers' hall",x,y,
                  [(2.22,1.81,.08,.079),(2.22,1.81,.32,.079),(2.09,1.74,.48,.060)],"stone_rough")
    box("Squared upper masonry of the academy",(x,y,1.64),(2.09,1.74,2.34),STONE,bevel=.022)
    for z in (.65,1.50,2.68):
        stone_courses("Hewn belt moulding",x,y,
                      [(2.09,1.74,z,.035),(2.20,1.82,z+.055,.04),(2.20,1.82,z+.113,.04)],LIME)
    roof(x,y,2.81,2.10,1.76,1.52,rafters=5)
    for end in (front,back):
        stepped_gable(x,end)
        block("Crowning stone die",(x,end,4.60),(.32,.31,.13),LIME)
        block("Bronze ridge crest",(x,end,4.72),(.16,.18,.15),"metal_copper")
    shade = plain("Shadow under college glazing",(.053,.057,.046),.56)
    for sign in (-1,1):
        for wy in (-.12,.41,.96):
            wx = sign*1.053
            block("Shadow of the paired college windows",(wx,wy,2.09),(.061,.28,.65),shade)
            block("Stone sill to the paired college windows",(wx,wy,1.74),(.128,.37,.078),LIME)
            block("Oak vertical mullion",(sign*1.10,wy,2.10),(.045,.048,.65),WOOD)
            block("Lintel of a side window",(wx,wy,2.44),(.12,.36,.079),LIME)
        for wy in (-.39,1.11):
            stone_courses("Corner buttress of the drill hall",sign*.99,wy,
                          [(.32,.33,.15,.049),(.31,.33,.89,.049),
                           (.22,.24,.99,.038),(.19,.23,2.56,.025)],LIME)
    # An actual arched porch joins the courtyard and hall. The old fortress motif
    # reappears on the low parapet of its reviewing balcony.
    for side in (-1,1):
        box("Thick stone gate pier",(side*.63,-.77,.79),(.33,.59,1.40),STONE,bevel=.022)
        box("Door jamb beside the recess",(side*.44,front-.055,.79),(.14,.24,1.25),LIME)
    block("Dark oak doors within the vaulted parade porch",(0,front-.019,.80),(.94,.056,1.32),WOOD)
    arch_barrel((0,-.79),(1,0),.475,1.10,1.76,.52)
    voussoir_arch(0,-1.06,1.10,.475,.122,.13,count=9,surface=LIME)
    block("Stone balcony above the porch",(0,-.79,1.81),(1.61,.74,.14),LIME)
    crenels("Crenellated reviewing balcony",(-.74,-1.10),(.74,-1.10),1.865,.12,.28,3)
    for z in (.19,.29):
        block("Wide shallow entry step",(0,-1.37+(z-.19)*1.45,z),(.99,.23,.11),LIME)
    lion_shield(0,front-.18,2.82)
    for sign in (-1,1):
        wx = sign*.71
        panel("Deep gable lancet",[(wx-.12,2.22),(wx-.12,2.86),(wx,3.08),
                                   (wx+.12,2.86),(wx+.12,2.22)],0,front-.108,.039,shade)
        block("Sill in the stepped front",(wx,front-.13,2.19),(.34,.115,.091),LIME)
        # Freestanding paired standards bracket the entry and stay below the monumental masonry.
        banner("west_europe",review,(sign*.92,-1.00,3.01),.34,.75,floor=.11)
        for offset in (0,.30):
            block("Oak seats at the drill yard edge",(sign*1.20,-.77+offset,.36),(.24,.32,.08),WOOD)
            block("Carved stone seat support",(sign*1.20,-.77+offset,.225),(.14,.15,.23),STONE)
