"""The Khanate's tiered felt palace and field command's drum gate."""

from math import cos, sin, tau

import bmesh

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, tube
from steppe_buildings import doorway, dwelling
from steppe_nomad import FELT, PALE_WOOD, TIMBER
from task263_steppe_military import belt, mane_standard


STYLE = "steppe_nomad"
PALACE = (0, .12)


def ribbed_roof(name, center, rings, bays):
    """Stitched radial gores turn under a bound, scalloped hem at each eave."""
    x, y = center
    divisions = bays*4

    def point(r, z, tension, angle):
        sag = .5 - .5*cos(bays*angle)
        rr = r - tension*.23*sag
        return (x + rr*cos(angle), y + rr*sin(angle), z - tension*sag)

    vertices = [point(r,z,t,tau*i/divisions) for r,z,t in rings for i in range(divisions)]
    faces = []
    for level in range(len(rings)-1):
        for i in range(divisions):
            a = level*divisions+i
            b = level*divisions+(i+1)%divisions
            faces.append((a,b,b+divisions,a+divisions))
    mesh(name,vertices,faces,FELT,smooth=True)
    for i in range(bays):
        angle = i*tau/bays
        seam = [point(r+.013,z+.014,t,angle) for r,z,t in rings[1:]]
        tube("Hand-bound radial lap in the felt",seam,.018,PALE_WOOD,sides=5)
    r,z,t = rings[1]
    tube("Smoked hide piping over the outer hem",
         [point(r+.009,z+.01,t,i*tau/divisions) for i in range(divisions+1)],.026,TIMBER,sides=6)


def open_gallery(center, radius, floor, head, count):
    x,y = center
    inner = radius*.76
    profile_z("Woven timber back wall inside the open gallery",
              [(inner,floor-.05),(inner,head+.06)],TIMBER,center=center,sides=count,cap=True)
    for i in range(count):
        angle,next_angle = i*tau/count,(i+1)*tau/count
        p = (x+radius*cos(angle),y+radius*sin(angle))
        q = (x+radius*cos(next_angle),y+radius*sin(next_angle))
        profile_z("Shaped wood post between projecting eaves",
                  [(.094,floor),(.105,floor+.10),(.073,floor+.16),(.070,head-.12),(.110,head-.06),(.108,head)],
                  PALE_WOOD,center=p,sides=8,cap=True)
        beam("Dark lintel over the open balcony",(*p,head-.02),(*q,head-.02),.115,.125,TIMBER,bevel=0)


def audience_palace(review):
    cx,cy = PALACE
    profile_z("Low loose-stone terrace under the great audience tent",
              [(2.32,.11),(2.32,.29),(2.24,.36),(2.20,.49)],"stone_rough",center=PALACE,sides=16,cap=True)
    profile_z("Oak decking above the removable terrace",
              [(2.22,.47),(2.28,.53),(2.28,.61)],PALE_WOOD,center=PALACE,sides=16,cap=True)
    profile_z("Tall lattice wall enclosed in saddle felt",
              [(1.88,.59),(1.98,.74),(2.00,1.39),(1.96,1.99),(1.86,2.10)],FELT,center=PALACE,sides=48,
              omit=lambda i: i in (34,35,36,37))
    belt("Dyed geometric girdle on the lower hall",PALACE,2.00,1.63,1.85)
    for i in range(24):
        angle = i*tau/24
        if i in (17,18,19):
            continue
        strap = [(cx+r*cos(angle+turn),cy+r*sin(angle+turn),z) for r,turn,z in
                 ((1.96,-.07,.69),(2.017,0,1.28),(1.98,.07,1.97))]
        tube("Diagonal keeper cinching the lower lattice wall",strap,.026,TIMBER,sides=5)
    doorway(cx,cy-1.93,.59,.90,1.38)
    banner(STYLE,review,(cx-.255,cy-1.995,1.86),.34,.91)
    for i in range(6):
        box("Wide, shallow approach step",(cx,-3.29+i*.226,.13+i*.044),
            (1.65-i*.051,.34,.13+i*.074),PALE_WOOD,bevel=.009)
    for side in (-1,1):
        beam("Gallery stair cheek",(.78*side,-3.23,.19),(.67*side,-2.00,.59),.098,.105,TIMBER,bevel=0)
    # Three broad load-bearing stages read as a single palace with deep dark
    # reveals. The roof crown itself supplies the height above the third eave.
    ribbed_roof("Broad spreading felt eave of the audience hall",PALACE,
                [(2.31,2.05,.10),(2.38,2.16,.11),(2.09,2.33,.065),(1.77,2.60,.035),
                 (1.46,2.97,0),(1.30,3.20,0)],12)
    profile_z("Deep balcony rim above the principal felt roof",
              [(1.32,3.12),(1.46,3.18),(1.49,3.26),(1.45,3.34)],TIMBER,center=PALACE,sides=12,cap=True)
    open_gallery(PALACE,1.25,3.31,3.86,12)
    ribbed_roof("Second, steeper run of hand-stitched felt",PALACE,
                [(1.61,3.82,.053),(1.74,3.95,.065),(1.49,4.13,.036),(1.17,4.40,.014),
                 (.94,4.69,0),(.79,4.89,0)],12)
    profile_z("Shoulder for the upper council chamber",
              [(.81,4.80),(.94,4.86),(.97,4.98),(.92,5.04)],TIMBER,center=PALACE,sides=12,cap=True)
    open_gallery(PALACE,.79,5.01,5.51,8)
    ribbed_roof("Crowned council canopy at the top of the palace",PALACE,
                [(1.09,5.46,.032),(1.16,5.58,.045),(.95,5.81,.015),(.64,6.17,0),
                 (.39,6.43,0),(.23,6.53,0)],8)
    profile_z("Worked copper rain collar and domed smoke cap",
              [(.22,6.49),(.27,6.54),(.28,6.60),(.23,6.66),(.15,6.72),(.060,6.76)],
              "metal_copper",center=PALACE,sides=24,cap=True)
    for sign in (-1,1):
        banner(STYLE,review,(cx+sign*.60,cy-1.14,3.78),.41,.55)


def palace_court(x, y, radius, rise):
    center = (x,y)
    profile_z("Separate planked annex terrace",[(radius+.10,.11),(radius+.10,.25)],
              TIMBER,center=center,sides=12,cap=True)
    profile_z("Low felt wall enclosing a satellite chamber",[(radius,.24),(radius+.025,.49),(radius,.95)],
              FELT,center=center,sides=20,omit=lambda i: i in (14,15))
    belt("Woven collar on the annex wall",center,radius+.031,.70,.80)
    ribbed_roof("Low domed annex roof",center,
                [(radius*1.07,.91,.03),(radius*1.15,1.01,.035),(radius*.92,1.16,.01),
                 (radius*.45,1.10+rise*.75,0),(.11,1.10+rise,0)],6)
    profile_z("Slatted vent and its felt cover",[(.13,1.07+rise),(.14,1.16+rise),(.055,1.23+rise)],
              TIMBER,center=center,sides=10,cap=True)
    doorway(x,y-radius,.25,.30,.65)
    # Light bentwood screens wrap the outer two edges around each annex.
    # Their inward ends remain open onto the central circular terrace.
    sx,sy = (1 if x>0 else -1),(1 if y>0 else -1)
    anchors = [(x-.52*sx,y+.90*sy),(x+.23*sx,y+.90*sy),(x+.82*sx,y+.79*sy),
               (x+.85*sx,y+.14*sy),(x+.83*sx,y-.55*sy)]
    for px,py in anchors:
        profile_z("Pegged courtyard post",[(.066,.10),(.068,.81),(.046,.87)],TIMBER,
                  center=(px,py),sides=8,cap=True)
    for p,q in zip(anchors,anchors[1:]):
        for h in (.34,.64):
            beam("Two removable rails around the annex court",(*p,h),(*q,h),.061,.060,PALE_WOOD,bevel=0)


def wonder(footprint, review):
    earth = foundation("Level earth precinct below the great encampment",footprint,.115,"earth_rammed")
    # A single triangle across seven tiles forces the packed soil swatch to
    # hold the entire repeated UV run. Planar cuts interpolate the existing UVs.
    ground = bmesh.new()
    try:
        ground.from_mesh(earth.data)
        bmesh.ops.triangulate(ground,faces=list(ground.faces))
        bmesh.ops.subdivide_edges(ground,edges=list(ground.edges),cuts=3,use_grid_fill=True)
        ground.to_mesh(earth.data)
    finally:
        ground.free()
    earth.data.update()
    audience_palace(review)
    for x,y,r,h in ((-2.49,-2.34,.63,.64),(2.47,-2.25,.72,.72),
                    (-2.48,2.26,.69,.79),(2.44,2.28,.73,.86)):
        palace_court(x,y,r,h)
    for side in (-1,1):
        mane_standard(side*1.44,-2.76,2.34,review,.59)
        # Narrow dark radial walks join the side arcades to the upper courts.
        for i in range(4):
            box("Radial timber approach above the trodden ground",(side*(1.79+.18*i),1.55+.16*i,.158),
                (.37,.39,.084),PALE_WOOD,bevel=0)


def drum_shell(x,y,z,radius):
    leather = plain("Buff hide stretched on the signal drum",(.39,.245,.132),.86)
    def ring(r,d,a):
        return (x+r*cos(a),y+d,z+r*sin(a))
    n = 32
    sections = ((radius*.90,-.265),(radius,-.22),(radius*1.04,-.06),(radius*1.04,.06),
                (radius,.22),(radius*.90,.265))
    verts = [ring(r,d,i*tau/n) for r,d in sections for i in range(n)]
    faces = [(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)
             for j in range(len(sections)-1) for i in range(n)]
    mesh("Bulging staved shell of the great muster drum",verts,faces,TIMBER)
    for side in (-1,1):
        head = [ring(radius*.92,side*.266,i*tau/n) for i in range(n)]
        order = tuple(range(n)) if side < 0 else tuple(reversed(range(n)))
        mesh("Stretched hide drum face",head,[order],leather)
        tube("Dark hoop binding the drum face",head+[head[0]],.035,PALE_WOOD,sides=6)
    for i in range(12):
        a = i*tau/12
        tube("Diagonal tension lace around the double head",
             [ring(radius*.95,-.265,a),ring(radius*1.055,0,a+.12),ring(radius*.95,.265,a+.24)],
             .017,PALE_WOOD,sides=6)
    for dx in (-.34,.34):
        tube("Slung hide belt from the drum to the yoke",
             [(x+dx,y-.17,z+radius*.65),(x+dx,y-.03,z+radius+.25),(x+dx,y+.17,z+radius*.65)],
             .037,TIMBER,sides=7)


def drum_gate(x,y,review):
    # The tower spans a through-gate. Its upper storey holds one very large
    # horizontal drum in a genuinely open bay beneath a broad hipped roof.
    for dx in (-.68,.68):
        for dy in (-.48,.48):
            p = (x+dx,y+dy)
            profile_z("Squared gatehouse pier above a splayed timber foot",
                      [(.156,.11),(.172,.29),(.126,.44),(.114,3.74),(.15,3.81)],TIMBER,
                      center=p,sides=8,cap=True)
            for height in (.54,2.40,3.52):
                profile_z("Rawhide collar at the timber joint",
                          [(.128,height),(.134,height+.024),(.131,height+.082)],
                          PALE_WOOD,center=p,sides=8)
        box("Removable felt-lined side panel of the lower gate",(x+dx,y,1.12),(.133,.95,1.70),FELT)
        for direction in (-1,1):
            beam("Crossed oak framing visible beside the gate",
                 (x+dx*1.12,y-direction*.47,.34),(x+dx*1.12,y+direction*.47,1.97),
                 .083,.087,PALE_WOOD,bevel=0)
        box("Felt cheek of the open drum loft",(x+dx,y+.26,3.10),(.12,.43,.99),FELT)
    for dy in (-.51,.51):
        box("Carved transom framing the high central opening",(x,y+dy,2.09),(1.64,.17,.26),TIMBER)
        beam("Cantilevered upper tie beam",(x-.82,y+dy,3.78),(x+.82,y+dy,3.78),
             .15,.18,PALE_WOOD,bevel=.005)
    box("Command gallery deck above the gate",(x,y,2.36),(1.85,1.41,.22),PALE_WOOD,bevel=.014)
    for px in (-.79,.79):
        box("Short timber cheeks beside the muster drum",(x+px,y,2.64),(.10,1.26,.40),TIMBER,bevel=.006)
    beam("Main yoke within the open gallery",(x-.71,y-.06,3.74),(x+.71,y-.06,3.74),
         .124,.137,TIMBER,bevel=.007)
    drum_shell(x,y-.055,2.998,.55)
    # A ridged, enclosed felt cap with clipped hips. The raised ridge belongs
    # to a substantial roof over the entire bay rather than a thin standard.
    def rim(width,depth,clip,z):
        a,b = width/2,depth/2
        return [(x+u,y+v,z) for u,v in ((-a+clip,-b),(a-clip,-b),(a,-b+clip),(a,b-clip),
                (a-clip,b),(-a+clip,b),(-a,b-clip),(-a,-b+clip))]
    layers = [rim(2.14,1.68,.23,3.78),rim(2.20,1.72,.23,3.88),rim(1.68,1.29,.23,4.12),
              rim(1.27,.78,.18,4.43),rim(.86,.31,.084,4.68)]
    faces = [(8*j+i,8*j+(i+1)%8,8*(j+1)+(i+1)%8,8*(j+1)+i) for j in range(4) for i in range(8)]
    faces.append(tuple(range(32,40)))
    mesh("Clipped, high felt roof over the muster gallery",[p for row in layers for p in row],faces,FELT)
    for i in range(8):
        tube("Bound seam up the hips of the command roof",[row[i] for row in layers[1:]],
             .021,PALE_WOOD,sides=6)
    box("Copper-capped ridge keeper",(x,y,4.72),(.88,.26,.105),"metal_copper",bevel=.017)
    for dx in (-.565,.565):
        banner(STYLE,review,(x+dx,y-.62,2.20),.31,.69)


def landmark_imperial_mil(footprint, review):
    foundation("Compacted parade ground of the ordnance command",footprint,.11,"earth_rammed")
    drum_gate(-.62,-.54,review)
    # The khan's actual council chamber stands behind the drum gallery. Its
    # lower continuous roof leaves the drum stage clear from the battle camera.
    center = (.65,.76)
    profile_z("Cased runners of the removable command tent",[(1.03,.11),(1.09,.20),(1.06,.34)],
              TIMBER,center=center,sides=16,cap=True)
    dwelling(.96,center,.34,2.03)
    doorway(center[0],-.20,.34,.57,.96)
    banner(STYLE,review,(1.12,-.13,1.42),.33,.68)
    for x,y,h in ((.74,-1.42,2.79),(1.53,-1.07,2.39),(-1.44,1.19,2.47)):
        mane_standard(x,y,h,review,.49)
    for x,y in ((1.46,.04),(1.53,.56),(-1.35,1.04)):
        box("Army pay chest with a pegged plank lid",(x,y,.36),(.49,.36,.41),TIMBER,bevel=.014)
        for dx in (-.15,.15):
            box("Forged strap on the marching chest",(x+dx,y,.36),(.045,.37,.423),"metal_iron",bevel=0)
    for i in range(4):
        box("Set-back timber steps to the council chamber",(.65,-.72+.13*i,.148+.024*i),
            (.61,.18,.074+.038*i),PALE_WOOD,bevel=0)
