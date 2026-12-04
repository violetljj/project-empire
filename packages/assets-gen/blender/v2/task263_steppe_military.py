"""Mounted court, stave fort, wheelwright's yard and muster grounds of the Khanate."""

from math import cos, pi, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, trim_uv, tube
from steppe_buildings import doorway, dwelling, pavilion
from steppe_nomad import FELT, PALE_WOOD, TIMBER


STYLE = "steppe_nomad"
BARK = "wood_bark"


def belt(name, center, radius, bottom, top):
    band = profile_z(name, [(radius, bottom), (radius, top)], STYLE, center=center, sides=24)
    trim_uv(band, STYLE, "woven_step_chevron", closed=True)


def shaft(name, center, base, height, width, surface=BARK):
    x, y = center
    return profile_z(name, [(width, base), (width * .96, height - .15),
                     (width * .78, height - .08), (width * .36, height)],
                     surface, center=(x, y), sides=7, cap=True)


def lookout(x, y, top, review):
    # A roofed gallery with real openings lets the sky show between the two eaves.
    center = (x, y)
    deck = top - 1.32
    eave = top - .62
    profile_z("Tapered stave watch house", [(.52, .15), (.60, .32), (.56, deck - .38),
              (.65, deck - .23), (.67, deck)], TIMBER, center=center, sides=8, cap=True)
    for i in range(8):
        a = tau * (i + .5) / 8
        dx, dy = cos(a), sin(a)
        beam("Battered exterior corner pilaster", (x + .56*dx, y + .56*dy, .24),
             (x + .60*dx, y + .60*dy, deck), .11, .11, PALE_WOOD, bevel=.008)
        beam("Gallery bearing post", (x + .57*dx, y + .57*dy, deck - .05),
             (x + .60*dx, y + .60*dy, eave + .035), .087, .088, TIMBER, bevel=.006)
        beam("Cantilever shoe under watch deck", (x + .51*dx, y + .51*dy, deck - .50),
             (x + .76*dx, y + .76*dy, deck - .08), .105, .097, TIMBER, bevel=.008)
    profile_z("Octagonal watch walk and kick rail", [(.72, deck - .11), (.77, deck - .055),
              (.77, deck + .16), (.73, deck + .19)], PALE_WOOD, center=center, sides=8, cap=True)
    profile_z("Felt lookout cap with a deep shadow lip",
              [(.82, eave - .085), (.88, eave - .05), (.86, eave + .014),
               (.46, eave + .20), (.17, top - .22)], FELT, center=center, sides=16)
    for i in range(8):
        a = tau*i/8
        tube("Larch ribs beneath the roof binding", [(x + r*cos(a), y + r*sin(a), z)
             for r,z in ((.865, eave + .012), (.465, eave + .215), (.16, top - .21))],
             .019, TIMBER, sides=5)
    profile_z("Rain cap on the lookout", [(.19, top - .24), (.19, top - .17), (.046, top)],
              TIMBER, center=center, sides=8, cap=True)
    for z in (.40, deck - .43):
        profile_z("Rawhide hoops around stave wall", [(.586, z), (.586, z + .07)],
                  PALE_WOOD, center=center, sides=8)
    banner(STYLE, review, (x, y - .66, deck - .10), .49, .76)


def castle(footprint, review):
    foundation("Trampled fort enclosure", footprint, .11, "earth_rammed")
    # The open segment faces the thick double plank doors.
    count = 63
    start, end = -pi/2 + .33, 3*pi/2 - .33
    outline = []
    for i in range(count):
        a = start + (end-start)*i/(count-1)
        x, y = 2.12*cos(a), 1.99*sin(a)
        top = 1.56 + .055*sin(2.7*i) + .055*cos(1.37*i)
        shaft("Earthfast palisade timber", (x,y), .10, top, .109, TIMBER if i%4 else BARK)
        outline.append((x,y))
    for z in (.54, 1.19):
        tube("Continuous bentwood wall binding", [(x*1.043, y*1.043, z) for x,y in outline],
             .038, PALE_WOOD, sides=6)
    for x in (-.70, .70):
        shaft("Portal jamb shaped from a single trunk", (x,-1.91), .10, 1.91, .131, TIMBER)
    for i in range(10):
        x = -.577 + .128*i
        box("Hewn plank of the paired fort gates", (x,-1.90,.79), (.126,.147,1.35),
            TIMBER if i%3 else PALE_WOOD, bevel=.007)
    for side in (-1, 1):
        beam("Diagonal facing batten", (.065*side,-2.00,.23), (.58*side,-2.00,1.28),
             .073,.075,PALE_WOOD,bevel=.006)
        for z in (.32,1.22):
            box("Iron hinge strap across door", (.35*side,-1.985,z),(.50,.029,.057),"metal_iron",bevel=0)
    for y, z, w in ((-1.90,1.58,1.67),(-1.94,1.73,1.87)):
        box("Stacked lintels at fort entry",(0,y,z),(w,.245,.15),TIMBER,bevel=.016)
    lookout(-1.27,.02,4.31,review)
    lookout(1.29,.53,4.40,review)
    dwelling(.86,(-.21,.77),.18,1.93)
    doorway(-.21,-.105,.20,.48,1.21)
    for i in range(5):
        box("Plank path between the watchers", (-.04,-1.66+.235*i,.146),
            (.86,.223,.075), PALE_WOOD, bevel=.006)
    banner(STYLE, review, (.02,-2.075,1.72), .43, .49)


def wheel(x, y, z, radius, facing=(1,0)):
    # A carriage wheel on edge: the centre of the rim is visibly open.
    dx, dy = facing
    def point(r, a, depth=0):
        return (x+dx*r*cos(a)-dy*depth, y+dy*r*cos(a)+dx*depth, z+r*sin(a))
    for r, thickness, material in ((radius,.038,TIMBER), (radius+.024,.014,"metal_iron")):
        tube("Bent felloe of a carriage wheel", [point(r,tau*i/22) for i in range(23)],
             thickness,material,sides=6)
    for i in range(4):
        angle = pi*i/4
        beam("Worn radial spoke", point(radius-.025, angle), point(radius-.025, angle+pi),
             .043,.046,PALE_WOOD,bevel=0)
    tube("Iron-bound wheel hub", [point(0,0,-.075),point(0,0,.075)],.073, TIMBER,sides=10)


def siege_workshop(footprint, review):
    foundation("Packed-earth wheelwright yard", footprint,.082,"earth_rammed")
    box("Scuffed low assembly deck",(-.09,.23,.145),(2.46,1.98,.135),TIMBER,bevel=.018)
    pavilion(-.30,.62,2.05,1.23,1.40,.29)
    # A slung wheel in the clear front bay gives the building its workshop silhouette.
    for x in (-1.01,.97):
        for y in (-1.02,-.30):
            beam("Splayed lifting frame", (x,y,.11),(x*.93,-.65,1.83),
                 .134,.14,TIMBER,bevel=.008)
        tube("Rope collar at the trestle head",[(x*.93-.08,-.70,1.73),
             (x*.93+.09,-.70,1.77),(x*.93+.09,-.59,1.80)],.025,PALE_WOOD,sides=5)
    beam("Crane crossbeam over the assembly bay",(-1.28,-.65,1.78),(1.20,-.65,1.92),
         .15,.16,PALE_WOOD,bevel=.012)
    beam("Runner on the overhanging crane beam",(-.39,-.65,1.79),(.24,-.65,1.83),
         .18,.19,TIMBER,bevel=.009)
    wheel(-.11,-.66,.79,.42)
    for s in (-1,1):
        tube("Leather sling around suspended wheel", [(-.11+s*.18,-.66,1.82),
             (-.11+s*.30,-.70,1.10),(-.11+s*.25,-.62,1.10)],
             .025, TIMBER,sides=6)
    wheel(.99,.36,.57,.34,(0,1))
    wheel(.91,.75,.51,.29,(0,1))
    for i in range(3):
        beam("Stacked peeled carriage shafts",(-1.23,.54+i*.13,.30),(-.17,1.06+i*.13,.30),
             .075,.078,PALE_WOOD,bevel=.006)
    banner(STYLE,review,(.83,-.71,1.75),.34,.53)


def mane_standard(x, y, height, review, width):
    shaft("Burnished mast of the riding court",(x,y),.1,height,.047,TIMBER)
    spar = height-.27
    beam("Horsehair standard crosspiece",(x-width*.5,y,spar),(x+width*.5,y,spar),
         .050,.052,PALE_WOOD,bevel=.006)
    hair = plain("Unbleached horsehair of the royal standard",(.44,.36,.245),.90)
    for i in range(5):
        px = x+(i-2)*width*.175
        profile_z("Bound tail of the khan's standard",[(.040,spar-.58-.037*abs(i-2)),
                  (.064,spar-.45),(.052,spar-.25),(.025,spar-.095)],
                  hair,center=(px,y+.023*sin(i)),sides=8,cap=True)
        tube("Leather loop around the horsehair",[(px,y,spar-.105),(px,y-.022,spar+.01)],
             .013,TIMBER,sides=6)
    banner(STYLE,review,(x,y-.04,spar-.16),width*.49,.44)


def khan_ger_fort(footprint, review):
    foundation("Compacted pad of the mobile royal court",footprint,.085,"earth_rammed")
    x,y = -.10,.21
    # Broad steps and a golden, tiered smoke crown mark the royal pavilion.
    profile_z("Low many-sided audience dais",[(1.17,.085),(1.23,.21),(1.23,.34)],
              TIMBER,center=(x,y),sides=16,cap=True)
    dwelling(1.01,(x,y),.33,1.76)
    belt("Broad royal woven frieze",(x,y),1.018,1.19,1.36)
    profile_z("Raised smoke vent under the gilt crown",[(.27,2.04),(.25,2.25)],
              TIMBER,center=(x,y),sides=16)
    for r,z in ((.48,1.93),(.31,2.18)):
        profile_z("Raised copper ridge over felt canopy",[(r,z),(r*1.02,z+.035),
                  (r*.77,z+.110),(r*.69,z+.16)],"metal_copper",center=(x,y),sides=20,cap=True)
    profile_z("Stepped finial on the khan's ger",[(.19,2.28),(.13,2.42),(.085,2.49),(.035,2.55)],
              "metal_copper",center=(x,y),sides=16,cap=True)
    doorway(x,-.839,.36,.68,1.10)
    for i in range(3):
        box("Broad audience step",(x,-1.333+i*.122,.114+i*.064),
            (1.04-i*.045,.212,.066+i*.050),PALE_WOOD,bevel=.008)
    for side in (-1,1):
        beam("Forked canopy post",(x+side*.58,-1.23,.15),
             (x+side*.58,-1.20,1.63),.082,.085,TIMBER,bevel=.008)
    cols = 9
    verts = [(x+(i/(cols-1)-.5)*1.45, py, z+.065*sin(pi*i/(cols-1)))
             for i in range(cols) for py,z in ((-.68,1.72),(-.97,1.73),(-1.33,1.58))]
    mesh("Cloth of gold over the audience door",verts,[(3*i+j,3*i+3+j,3*i+4+j,3*i+1+j)
         for i in range(cols-1) for j in range(2)],"cloth_linen")
    tube("Gilt piping of the entrance canopy",verts[2::3],.027,"metal_copper",sides=6)
    for side,h in ((-1,2.56),(1,3.32)):
        mane_standard(side*1.14,-.66,h,review,.44)
    banner(STYLE,review,(x-.21,-.886,1.39),.28,.63)


def landmark_castle_mil(footprint, review):
    foundation("Riding academy parade court",footprint,.094,"earth_rammed")
    # The academy's roof runs between high timber forks. Its lifted ends and
    # lower centre make a saddle silhouette over a raised, open reviewing stand.
    box("Larch viewing stand",(-.04,.22,.33),(2.60,1.94,.45),TIMBER,bevel=.024)
    for i in range(4):
        box("Planned approach to reviewing stand",(-.03,-1.32+i*.15,.12+i*.096),
            (1.07,.238,.10+i*.089),PALE_WOOD,bevel=.008)
    for x in (-.96,.91):
        for y in (-.43,.85):
            beam("Raked parade pavilion post", (x,y,.53),(x*1.10,y+.04,2.60),
                 .13,.13,TIMBER,bevel=.012)
            beam("Open elbow under felt canopy",(x,y+.02,1.97),
                 (x*.53,y+.06,2.54),.10,.10,PALE_WOOD,bevel=.006)
        beam("Split timber ridge fork",(x*.82,.22,2.24),(x*1.36,.22,3.89),
             .116,.12,TIMBER,bevel=.009)
        beam("Short inner ridge fork",(x, .22,2.62),(x*.89,.22,3.40),
             .085,.09,PALE_WOOD,bevel=.008)
    cols = 13
    def cover(i,j):
        u = 2*i/(cols-1)-1
        edge = abs(j)/2
        ridge = 3.18+.58*abs(u)**2.4
        eave = 2.39+.18*u*u
        return (-.025+1.30*u,.22+j*.50,
                (1-edge)*ridge+edge*eave-.09*sin(pi*edge)-.045*sin(i*pi/3)**2)
    verts = [cover(i,j) for i in range(cols) for j in range(-2,3)]
    mesh("Suspended sweep of the academy felt canopy",verts,[(i*5+j,(i+1)*5+j,
         (i+1)*5+j+1,i*5+j+1) for i in range(cols-1) for j in range(4)],FELT)
    tube("Curved ridge rope", [cover(i,0) for i in range(cols)], .041,TIMBER,sides=7)
    for j in (-2,2):
        tube("Rolled edge of the awning",[cover(i,j) for i in range(cols)],.047,PALE_WOOD,sides=7)
    for i in (0,3,6,9,12):
        tube("Visible joined felt panels",[cover(i,j) for j in range(-2,3)],.019,"cloth_wool",sides=5)
    for x in (-1.08,.99):
        for py in (-.56,1.12):
            box("Capped corners of the open parade deck",(x,py,.87),(.137,.138,.69),TIMBER,bevel=.007)
        for z in (.78,1.07):
            beam("Round side rail",(x,-.56,z),(x,1.12,z),.07,.07,PALE_WOOD,bevel=.004)
    for x in (-.84,.81):
        banner(STYLE,review,(x,-.78,2.49),.48,.83)
    for x in (-.64,.59):
        box("Stepped bench in open gallery",(x,.67,.80),(.68,.24,.085), PALE_WOOD,bevel=.009)
        for dx in (-.19,.19):
            box("Pegged bench foot",(x+dx,.67,.67),(.078,.18,.21),TIMBER,bevel=.004)


def field_stakes(footprint, review):
    foundation("Shallow trampled verge",footprint,.040,"earth_rammed")
    # Three forked timber silhouettes and a short regimental tab read at map scale.
    for i,x in enumerate((-.31,-.045,.24)):
        for direction in (-1,1):
            points = [(x-.044,direction*.29,.073),(x+.022,direction*.035,.33),
                      (x+.075,-direction*.19,.55+.043*i)]
            tube("Weathered forked field timbers",points,.056,BARK,sides=7)
            tip = points[-1]
            mesh("Pale hewn end grain",
                 [(tip[0]+.054*cos(a*tau/7),tip[1]+.045*sin(a*tau/7),tip[2]-.02)
                  for a in range(7)]+[(tip[0]+.021,tip[1]-.055*direction,tip[2]+.085)],
                 [(a,(a+1)%7,7) for a in range(7)],PALE_WOOD)
        for z in (.29,.34):
            tube("Broad leather binding",[(x-.066,-.068,z),(x+.063,-.066,z+.028),
                 (x+.065,.075,z+.042),(x-.062,.076,z+.041)],.013,TIMBER,sides=5)
    tube("Connecting peeled larch rail",[(-.43,.011,.30),(.02,.021,.35),(.44,.031,.357)],
         .052,PALE_WOOD,sides=8)
    banner(STYLE,review,(.20,-.11,.51),.24,.28)
