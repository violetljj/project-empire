"""The Khanate town center, with felt, tied rafters and a timber platform."""

from math import cos, pi, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, mesh, plain, profile_z, trim_uv, tube

TIMBER = "wood_old_planks"
PALE_WOOD = "wood_planed"
FELT = "cloth_felt"
STONE = "stone_rough"
SIDES = 40


def platform(footprint):
    foundation("Rough stone footings", footprint, .106, STONE)
    box("Dark larch sill", (0,.019,.205),(3.56,3.27,.239),TIMBER,bevel=.033)
    for i in range(16):
        x=3.56*((i+.5)/16-.5)
        box("Individually laid deck board", (x,.019,.343),(.211,3.28,.071),TIMBER,bevel=.008)
    for sign in (-1,1):
        for x in (-1.58,-.80,0,.80,1.58):
            box("Raised platform supports", (x,sign*1.55,.19),(.127,.17,.317),PALE_WOOD)
    for x in (-1.64,1.64):
        for y in (-1.53,-.76,0,.76,1.51):
            box("Low square railing post", (x,y,.57),(.126,.124,.47),TIMBER)
        for z in (.53,.72):
            beam("Dark platform side rail", (x,-1.53,z),(x,1.52,z),.063,.069,TIMBER,bevel=.008)
    for i in range(4):
        box("Hand-worn stair tread", (0,-1.76+i*.102,.046+i*.084),(1.35,.242,.087),
            PALE_WOOD,bevel=.012)


def wrap_band(name, radius, low, high, center, band):
    wrapped=profile_z(name,[(radius,low),(radius*.998,high)],"steppe_nomad",center=center,sides=SIDES)
    trim_uv(wrapped,"steppe_nomad",band,closed=True)


def ger(center=(0,.10)):
    x,y=center
    rope=plain("Dark twisted horsehair and hemp",(.064,.049,.030),.85)
    felt_edge=plain("Dark smoke opening",(.095,.073,.048),.91)
    # A real break in the shell leaves a visible doorway.
    opening = lambda i: abs(i+.5-SIDES*.75) < 2.25
    wall=[(1.30,.372),(1.38,.51),(1.399,.77),(1.39,1.18),(1.363,1.44)]
    profile_z("Folded felt side walls",wall,FELT,center=center,sides=SIDES,omit=opening)
    roof=[(1.405,1.418),(1.412,1.47),(1.332,1.563),(1.115,1.73),(.810,1.95),(.461,2.145),(.247,2.24)]
    profile_z("Sloped felt roof panels",roof,FELT,center=center,sides=SIDES)
    profile_z("Smoke crown raised rim",[(.252,2.232),(.260,2.276),(.237,2.306),(.195,2.306),(.193,2.262),
              (.246,2.240)],TIMBER,center=center,sides=28)
    profile_z("Dark recessed crown opening",[(.197,2.225),(.198,2.235)],felt_edge,center=center,sides=28,cap=True)
    for i in range(7):
        angle=tau*i/7
        beam("Exposed crown spoke", (x+.028*cos(angle),y+.028*sin(angle),2.275),
             (x+.221*cos(angle),y+.221*sin(angle),2.27),.021,.023,PALE_WOOD,bevel=.003)

    wrap_band("Rust dyed council-girdle weave",1.400,1.145,1.325,center,"woven_step_chevron")
    wrap_band("Baked rope-bound eaves",1.424,1.420,1.491,center,"eave_lashed_rope")
    profile_z("Lower wrapped welt",[(1.397,.48),(1.418,.511),(1.413,.536),(1.391,.541)],
              rope,center=center,sides=SIDES)
    for i in range(14):
        angle=tau*i/14
        points=[]
        for r,z in roof[1:]:
            points.append((x+(r+.012)*cos(angle),y+(r+.012)*sin(angle),z+.014))
        tube("Roof run of tied horsehair",points,.0155,rope,sides=7)
    for i in range(16):
        angle=tau*(i+.38)/16
        if abs(angle-tau*.75)<.31:
            continue
        points=[]
        for r,z,shift in ((1.405,.50,-.089),(1.417,.81,-.038),(1.407,1.15,.060),(1.385,1.435,.101)):
            points.append((x+r*cos(angle+shift),y+r*sin(angle+shift),z))
        tube("Laced external support",points,.014,rope,sides=7)
    return felt_edge


def entry(shadow):
    for x in (-.461,.461):
        box("Deep carved larch jamb", (x,-1.282,.911),(.157,.165,1.064),TIMBER,bevel=.018)
        box("Threshold pillar shoe", (x,-1.315,.455),(.202,.22,.144),STONE,bevel=.014)
    box("Recessed dark interior", (0,-1.11,.892),(.81,.026,.915),shadow,bevel=.004)
    canvas=plain("Warm raw linen door curtain",(.30,.217,.142),.90)
    for sign in (-1,1):
        strips = [(sign*v,-1.279+.025*cos(tau*v/.114),z) for v in (.095,.15,.21,.27,.34,.43)
                  for z in (.43+.55*(.43-v),1.39)]
        faces=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(5)]
        mesh("Draped entry curtain",strips,faces,canvas)
    box("Heavy larch lintel", (0,-1.301,1.469),(1.118,.198,.209),TIMBER,bevel=.018)
    face=mesh("Carved stepped lintel facing",
              [(-.535,-1.403,1.393),(.535,-1.403,1.393),(.535,-1.403,1.541),(-.535,-1.403,1.541)],
              [(0,1,2,3)],"steppe_nomad")
    trim_uv(face,"steppe_nomad","door_stepped_lintel")


def standard():
    pole_x,pole_y=1.50,-.274
    beam("Tall council standard pole", (pole_x,pole_y,.394),(pole_x,pole_y,3.05),
         .089,.089,TIMBER,bevel=.012)
    cross_z=2.763
    beam("Worn horsehair standard spar", (pole_x-.18,pole_y,cross_z),(pole_x+.19,pole_y,cross_z),
         .047,.048,PALE_WOOD,bevel=.007)
    horsehair=plain("Unbleached horsehair",(.43,.350,.249),.82)
    for i in range(11):
        x=pole_x-.15+i*.028
        points=[(x,pole_y,cross_z-.012),(x+.035,pole_y-.015,cross_z-.155),
                (x+.081,pole_y-.058,cross_z-.31-abs(i-5)*.011)]
        tube("Separately hanging horsehair tassel",points,.0135,horsehair,sides=6)
    profile_z("Small dark metal standard finial",[(.047,3.02),(.030,3.09),(.009,3.20)],
              "metal_iron",center=(pole_x,pole_y),sides=12,cap=True)


def audience_porch():
    y_front,y_back=-1.901,-1.190
    z_front,z_back=1.51,1.71
    rows=[]
    for i in range(9):
        x=(i-4)*.196
        ridge=.072*(1-(x/.81)**2)
        rows.extend(((x,y_front,z_front+ridge),(x,-1.51,1.63+ridge),(x,y_back,z_back+ridge)))
    cover=[(3*i+j,3*(i+1)+j,3*(i+1)+j+1,3*i+j+1) for i in range(8) for j in range(2)]
    mesh("Pitched felt porch cover",rows,cover,FELT,smooth=True)
    tube("Folded outer hem",rows[::3],.022,"cloth_wool",sides=7)
    for x in (-.667,.667):
        box("Carved audience porch post foot",(x,-1.763,.444),(.216,.237,.132),STONE,bevel=.017)
        beam("Scarfed larch audience post",(x,-1.763,.492),(x,-1.763,1.565),.109,.107,TIMBER)
        beam("Porch roof side rafter",(x,y_front+.03,z_front-.034),(x,y_back,z_back-.022),.051,.067,PALE_WOOD)
        beam("Tied audience porch brace",(x,-1.763,1.236),(x*.60,-1.763,1.515),.056,.068,TIMBER)
    beam("Porch eaves beam",(-.754,-1.763,1.522),(.754,-1.763,1.522),.080,.077,TIMBER)
    beam("Porch timber joins the entry head",(-.706,-1.218,1.651),(.706,-1.218,1.651),.105,.114,TIMBER)


def upper_lantern():
    center=(0,.10)
    profile_z("Dark raised smoke-lantern platform",[(.590,2.34),(.610,2.38),(.591,2.437)],
              TIMBER,center=center,sides=32,cap=True)
    for i in range(8):
        a=tau*i/8
        beam("Tied smoke-lantern post",(.502*cos(a),.10+.502*sin(a),2.431),
             (.463*cos(a),.10+.463*sin(a),2.672),.057,.06,TIMBER)
        beam("Raking larch supports to felt roof ribs",(.674*cos(a),.1+.674*sin(a),2.007),
             (.553*cos(a),.1+.553*sin(a),2.381),.061,.058,TIMBER)
    profile_z("Felt cap above smoke lantern",[(.625,2.651),(.638,2.694),(.487,2.786),(.238,2.913),(.091,2.960)],
              FELT,center=center,sides=32,cap=True)
    profile_z("Small copper vent surround",[(.111,2.924),(.115,2.963),(.096,2.999),(.075,2.977)],
              "metal_copper",center=center,sides=20)


def town_center(footprint, age, decals):
    platform(footprint)
    interior=ger()
    entry(interior)
    standard()
    banner("steppe_nomad",decals,(1.37,-.53,2.785),.68,.80,support=PALE_WOOD)
    if age in ("feudal", "castle"):
        wrap_band("Council's outer woven fascia",1.416,.665,.81,(0,.10),"woven_diamond")
        audience_porch()
    if age == "castle":
        upper_lantern()
        banner("steppe_nomad",decals,(-1.46,-.42,2.73),.57,.71,
               support=PALE_WOOD,floor=.4)
