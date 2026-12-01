"""The thick drum-seat court and the brick smelting exchange."""

import math

from identity_centers_forms import blocks, gable, rail_grid, rounded_arch, round_lid, staircase
from identity_centers_marks import cloth
from mesh import beam, box, mesh, profile_z, tube


def drum_court(work, center, radius, floor, dr_height, stone, brick, dark):
    x,y = center
    top = floor+dr_height
    # Keep buttress rings distinct from the narrow round-headed window apertures.
    profile_z("Broad squared-off drum base",[(radius+.07,floor-.01),(radius+.1,floor+.06),
              (radius-.015,floor+.124)],stone,center=center,sides=32,cap=True)
    profile_z("Dark interior behind the arcaded drum",
              [(radius*.82,floor+.12),(radius*.82,top-.026)],dark,center=center,sides=32)
    omit = lambda i: i%4 in (1,)
    profile_z("Heavy drum with eight cutout windows",
              [(radius,floor+.124),(radius,top-.071)],stone,center=center,sides=32,omit=omit)
    profile_z("Brick voussoir belt below the dome",[(radius-.015,top-.086),(radius+.018,top-.049),
              (radius+.036,top+.019)],brick,center=center,sides=32,cap=True)
    if work.detailed:
        for i in range(8):
            angle = math.tau*i/8+.08
            a=(x+radius*math.cos(angle),y+radius*math.sin(angle),floor+.113)
            b=(a[0],a[1],top-.060)
            beam("Marble strips on heavy pilasters",a,b,.067,.066,stone,bevel=.012)
    return top


def half_dome(origin, axis, depth, span, height, surface):
    """A roof over a projecting apse, with its flat side joined to the drum seat."""
    x,y,z = origin
    dx,dy = axis
    slices, rings = 16, 7
    verts = []
    for row in range(rings):
        lift = math.pi*row/(2*rings)
        for col in range(slices+1):
            angle = math.pi*(col/slices-.5)
            forward = depth*math.cos(angle)*math.cos(lift)
            cross = span*math.sin(angle)*math.cos(lift)
            verts.append((x+dx*forward-dy*cross,y+dy*forward+dx*cross,z+height*math.sin(lift)))
    apex = len(verts)
    verts.append((x,y,z+height))
    stride = slices+1
    faces = [(i,i+1,i+stride+1,i+stride)
             for i in range((rings-1)*stride) if i%stride != slices]
    faces.extend((apex-stride+i,apex-stride+i+1,apex) for i in range(slices))
    faces.append(tuple(range(stride))[::-1])
    faces.append(tuple(range(0,apex,stride))+(apex,)+tuple(range(apex-1,0,-stride)))
    mesh("Seamed slate half dome over cardinal apse",verts,faces,surface,smooth=True)


def byzantine_med(work):
    stone = work.surface("stone_ashlar")
    bright = work.surface("stone_limestone")
    brick = work.surface("plaster_clay")
    tiles = work.surface("tile_slate")
    wood = work.surface("wood_old_planks")
    dark = work.tint("Dark passage through thick walls",(.032,.029,.023))
    bronze = work.surface("metal_copper")
    tier = work.tier

    work.pad("White stone court paving", .18, stone)
    body = .92+.15*tier
    floor=.18
    cornice = floor+body
    court_y = .10
    blocks("Square masonry base with raised joint courses", (0,court_y,floor),(3.02,3.02,body),
           bright,4+tier)
    box("Continuous square stone wall backing", (0,court_y,floor+body/2),(2.93,2.93,body),
        stone,bevel=.040)
    box("Heavy square court cornice",(0,court_y,cornice+.013),(3.13,3.13,.103),
        brick,bevel=.024)
    box("Raised square limestone seat beneath the drum",(0,court_y,cornice+.181),
        (1.96,1.96,.32),
        bright,bevel=.024)
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        apse_offset = 1.04
        apse_y = court_y+dy*apse_offset
        axis = (dx,dy)
        span = .80+.039*tier
        half_dome((dx*apse_offset,apse_y,cornice+.082),axis,.79,span,.125,brick)
        half_dome((dx*apse_offset,apse_y,cornice+.173),axis,.74,span-.057,.59+.072*tier,tiles)
    radius=.82+.032*tier
    drum=drum_court(work,(0,court_y),radius,cornice+.31,.52+.129*tier,stone,brick,dark)
    dome_r=radius+.070
    dome_h=.551+.074*tier
    round_lid("Raised neutral seamed lead dome",(0,court_y),dome_r,drum+.014,dome_h,
              tiles,sides=48,rings=8)
    if work.detailed:
        for i in range(10):
            angle = math.tau*i/10
            path=[]
            for j in range(7):
                s = math.pi*.5*j/7
                path.append((dome_r*math.cos(s)*math.cos(angle),
                            court_y+dome_r*math.cos(s)*math.sin(angle),
                            drum+.021+dome_h*math.sin(s)))
            tube("Muted seam on broad dome",path,.016,tiles,sides=5)
    profile_z("Wide, low dome lantern",
              [(.225,drum+dome_h-.022),(.211,drum+dome_h+.107),(.252,drum+dome_h+.129),
               (.173,drum+dome_h+.218+.035*tier)],tiles,center=(0,court_y),sides=24,cap=True)

    # A civic porch sits inside a visibly thicker wall than the well market.
    entry_y = -1.425
    box("Shadow within deep court threshold", (0,entry_y,.49),(.81,.060,.65),dark,
        bevel=.017)
    rounded_arch("Banded marble entrance", (0,entry_y-.103,.193),.71,.47,.12,.21,
                 bright,n=9 if work.detailed else 7)
    staircase("Wide civic threshold",0,-1.97,.18,.91,.49,.126,3,bright)
    for x in (-1.10,1.10):
        box("Twin buttress of the heavy primary wall",(x,-1.400,.60+.05*tier),(.52,.34,.84+.08*tier),
            stone,bevel=.030)
        box("Brick belt between white stone plates",(x,-1.565,.745+.05*tier),(.58,.103,.105),
            brick,bevel=.014)
        if tier:
            box("Higher side step of the wall",(x,-1.48,.84+.12*tier),
                (.53,.249,.38+.08*tier),bright,bevel=.026)
        if work.detailed:
            work.strip("Civic gold and plum mosaic border", "mosaic_plum_border",x-.23,x+.23,
                       -1.575,-1.575,.48,.095)
    if tier == 2:
        for y in (-.49,1.40):
            box("Wide side rampart projection",(1.52,y,.53),(.45,.62,1.06),bright,bevel=.026)
            box("Brick reveal on rampart foot",(1.61,y,.46),(.31,.65,.14),brick,bevel=.017)
    if work.detailed:
        for y in (-.63,.12,.88):
            box("Side wall stone recess",(1.516,y,.55+.1*tier),(.038,.24,.31),dark,bevel=.012)
            rail_grid("Museum bronze grille",(1.539,y,.55+.1*tier),.23,.29,bronze,2,side=True)
    cloth(work,(-1.13,-1.62,1.055+.15*tier),(.86,.83+.11*tier),wood,hint="Color on the deep court frontage")
    cloth(work,(1.802,.51,1.145+.14*tier),(.99,.87+.12*tier),wood,
          side=True,pole=.24,hint="Wall apron banner")


def kiln_emission(work):
    glow = work.tint("Dull ocher radiance in furnace recess",(.455,.122,.020),.93)
    if work.detailed:
        shader = glow.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Emission Color"].default_value=(.68,.14,.017,1)
        shader.inputs["Emission Strength"].default_value=.82
    return glow


def flue(center, floor, high, width, iron, brick, cap, *, sides=16):
    shape = [(width*.6,floor),(width*.575,floor+.21),(width*.47,floor+.26),
             (width*.41,high-.23),(width*.49,high-.08),(width*.48,high),
             (width*.35,high),(width*.34,high-.17)]
    profile_z("Segmented chimney with a hollow black throat",shape,iron,center=center,sides=sides)
    profile_z("Brick base of the furnace vent",[(width*.71,floor-.04),(width*.68,floor+.14),
              (width*.57,floor+.26)],brick,center=center,sides=sides,cap=True)
    profile_z("Muted chimney collar",[(width*.47,high-.209),(width*.48,high-.14)],cap,
              center=center,sides=sides)


def ironforge_guild(work):
    brick = work.surface("plaster_clay")
    stone = work.surface("stone_rough")
    iron = work.surface("metal_iron")
    oak = work.surface("wood_old_planks")
    copper = work.surface("metal_copper")
    dark = work.tint("Dark interior refractory soot",(.028,.023,.019),.89)
    glow = kiln_emission(work)
    tier=work.tier

    work.pad("Cinder yard with compressed rail beds", .16,work.surface("terrain_talus"))
    floor=.16
    furnace=(.37,.54)
    width, depth = 2.94,1.88
    height = .92+.14*tier
    top=floor+height
    box("Foundry wall with recessed workshop shoulders", (*furnace,floor+height/2),(width,depth,height),
        brick,bevel=.041)
    box("Furnace's refractory foundation",(*furnace,.25),(width+.12,depth+.08,.174),stone,
        bevel=.027)
    box("Iron curb around furnace plinth",(*furnace,top-.061),(width+.075,depth+.063,.124),iron,
        bevel=.027)
    gable("Folded neutral plate on low foundry bay",(furnace[0]-.37,.53),2.32,2.019,
          top+.02,.32+.05*tier,iron,upsweep=.009)
    flue((1.14,1.07),top-.015,2.74+.27*tier,.75,iron,brick,copper,sides=16)
    if tier:
        flue((-.51,1.22),top+.03,2.34+.22*tier,.55,iron,brick,iron,sides=12)
        box("Tall, buttressed ore feed hopper",(1.33,1.13,top+.104),(.57,.63,.60),iron,
            bevel=.027)
    if tier == 2:
        flue((-.85,.22),top-.05,2.42,.53,iron,brick,iron,sides=12)

    mouth=.538
    front=-.423
    box("Furnace mouth recess",(mouth,front-.047,.57),(.74,.092,.68),dark,bevel=.016)
    rounded_arch("Wide refractory draw arch",(mouth,front-.115,.256),.64,.37,.109,.161,
                 stone,n=8 if work.detailed else 6)
    box("Banked hearth visible under dark sooty lip",(mouth,front-.099,.453),(.422,.027,.177),
        glow,bevel=.019)
    for i in range(5):
        x=mouth-.195+i*.098
        beam("Heavy firing-grate bar",(x,front-.144,.355),(x,front-.144,.567),.029,.03,
             iron,bevel=.006)
    for x in (-.98,1.37):
        box("Squared brick face buttress",(x,front-.047,.53),(.24,.218,.77),brick,bevel=.018)
    box("Roller room window deep shadow",(-.565,front-.045,.568),(.53,.082,.39),
        dark,bevel=.016)
    if work.detailed:
        rail_grid("Cast roller-room light grate",(-.565,front-.098,.565),.48,.345,iron,3)
        work.strip("Riveted beam over ground furnace chamber","eave_cast_bracket",-1.0,1.56,
                   front-.154,front-.154,top-.16,.105)
        tube("Separate crooked copper duct on rear wall",[(1.756,.18,.70),(1.756,.18,1.09),
             (1.743,.78,1.144),(1.748,.83,1.438),(1.24,.88,1.49)],.047,copper,sides=8)
    for x in (mouth-.274,mouth+.274):
        beam("Parallel ore-track rails",(x,-1.956,.227),(x,front-.023,.31),
             .053,.061,iron,bevel=.008)
    for i in range(7):
        y=-1.86+i*.207
        box("Dark timber railroad sleeper",(mouth,y,.189+.008*i),
            (.733,.105,.081),oak,bevel=.010)
    if tier:
        upper = 1.27+.212*tier
        for x,y in ((-1.51,-.92),(1.65,-.92),(-1.51,.16),(1.65,.16)):
            beam("Hoist gantry dark timber footing", (x,y,.19),(x,y,upper),.123,.123,oak)
        for y in (-.91,.16):
            beam("Paired overhead hoist rails",(-1.62,y,upper),(1.79,y,upper),.102,.112,iron)
        for side in (-1,1):
            x=side*1.49
            beam("Diagonal gantry bracing",(x,-.905,upper-.31),(x,-.57,upper-.048),
                 .093,.094,iron,bevel=.010)
        box("Suspended lift block",(mouth,-.91,upper-.199),(.245,.209,.24),iron,bevel=.020)
    if tier == 2:
        for x in (-1.24,1.31):
            beam("Tall delivery duct support",(x,-.42,1.64),(x,-.42,2.15),.13,.131,iron)
        tube("Shallow bent assay pipe", [(-1.28,-.39,2.08),(1.29,-.39,2.08),
             (1.48,-.27,2.07),(1.48,-.155,1.71)],.075,iron,sides=8)
    cloth(work,(-.82,-.633,1.16+.155*tier),(.94,.86+.09*tier),iron,
          pole=.183,hint="Guild foreman's textile sign")
    cloth(work,(1.835,.16,1.32+.17*tier),(.92,.92+.07*tier),iron,
          side=True,pole=.19,hint="Furnace yard guild banner")
