"""Working yards of the guild: grain, charcoal, water power and timber traffic."""

from math import cos, pi, sin, tau

from mesh import beam, box, material, mesh, profile_z, tube
from task241.identity_centers_forms import gable
import task280_guild_roofwork as roofer


YARDS = {"archery_range","arsenal","barracks","blacksmith","dock","farm","granary",
         "guild_armory","iron_rail_depot","lumber_camp","market","mill","mining_camp",
         "siege_workshop","stable","steam_foundry","war_camp"}


def wheel(a,x,y,z,r, *, paddles=False):
    """Edge-on timber rim in the XZ plane; spokes reach its inner edge."""
    n=12
    rings=[]
    for yy in (y-r*.14,y+r*.14):
        for rad in (.82*r,r):
            rings.extend((x+rad*cos(tau*i/n),yy,z+rad*sin(tau*i/n)) for i in range(n))
    quads=[]
    for i in range(n):
        j=(i+1)%n
        for q,p in ((0,1),(1,3),(3,2),(2,0)):
            quads.append((q*n+i,q*n+j,p*n+j,p*n+i))
    mesh("Hardwood wheel felloes",rings,quads,a.wood)
    for i in range(4):
        c,s=cos(i*pi/4),sin(i*pi/4)
        beam("Hewn radial spoke",(x+c*r*.86,y,z+s*r*.86),(x-c*r*.86,y,z-s*r*.86),
             r*.11,r*.12,a.oak,bevel=0)
    beam("Iron axle end",(x,y-r*.235,z),(x,y+r*.235,z),r*.24,r*.24,a.iron,bevel=.006)
    if paddles:
        for i in range(n):
            c,s=cos((i+.5)*tau/n),sin((i+.5)*tau/n)
            beam("Water lifting board",(x+c*r*.97-s*r*.16,y,z+s*r*.97+c*r*.16),
                 (x+c*r*.97+s*r*.16,y,z+s*r*.97-c*r*.16),r*.135,r*.55,a.wood,bevel=0)


def canopy(a,x,y,w,d,z,h,roof):
    for sx in (-1,1):
        for sy in (-1,1):
            box("Oak arcade post",(x+sx*w*.46,y+sy*d*.44,z+h*.5),
                (.070,.076,h),a.wood,bevel=.004)
    roof_w, roof_d, rise=w*1.04,d*1.08,d*.31
    top=z+h
    gable("Covered bays under the guild roof",(x,y),roof_w,roof_d,top,rise,roofer.covering(a,roof))
    roofer.ridge(a,x,y,top+rise,roof_w,roof_d)
    for sign in (-1,1):
        box("Black iron lip around the open-shed eaves",(x,y+sign*roof_d*.5,top),
            (roof_w,.031,.050),a.iron,bevel=0)
    if roof==a.sheet:
        # Raised folds follow both slopes of the slight change of pitch.
        for xx in (x-w*.271,x+w*.272):
            for sign in (-1,1):
                tube("Standing fold of the sheet covering",
                     [(xx,y+sign*roof_d*.5,top+.007),(xx,y+sign*roof_d*.24,top+rise*.58+.012),
                      (xx,y,top+rise+.008)],.015,a.iron,sides=5)
    else:
        box("Iron ridge flashing at the peak",(x,y,top+rise),(roof_w*.989,.042,.037),a.iron,bevel=0)
    beam("Arcade plate",(x-w*.49,y-d*.44,z+h-.025),(x+w*.49,y-d*.44,z+h-.025),
         .074,.086,a.oak,bevel=.003)


def stock(a,x,y,w, *, bars=False):
    for layer in range(2):
        count=3-layer
        for i in range(count):
            yy=y+.117*(i-(count-1)*.5)
            z=.12+layer*.098
            if bars:
                box("Stack of rectangular billets",(x,yy,z),(w,.102,.098),a.iron,bevel=.005)
            else:
                tube("Bark-covered roundwood, cut ends exposed",[(x-w*.5,yy,z),(x+w*.5,yy,z)],
                     .063,a.oak,sides=7)


def crane(a,x,y,h,reach):
    box("Slewing crane post",(x,y,.07+h*.5),(.129,.139,h),a.wood,bevel=.010)
    x1,y1=x-reach,y-.16
    beam("Timber unloading derrick",(x+.078,y,h-.04),(x1,y1,h+.18),.073,.088,a.wood,bevel=.006)
    beam("Triangular knee of crane",(x,y,h*.48),(x1+.12,y1+.028,h+.13),.063,.067,a.oak,bevel=.004)
    box("Iron journal round the timber crane pivot",(x,y,h*.46),(.149,.161,.092),a.iron,bevel=.003)
    box("Square iron ferrule on the hoist head",(x1+.035,y1+.010,h+.164),
        (.074,.099,.066),a.iron,bevel=.003)
    tube("Slack dark hemp line",[(x1,y1,h+.16),(x1-.012,y1,h*.48)],.012,a.dark,sides=5)


def forge(a,role):
    w,d=a.w,a.d
    if role=="guild_armory":
        # The modest two-tile armourers' shop is not a generic depot: its display
        # bay carries three polished breastplates below the tall hoist gable.
        a.hall(-.12,.22,1.19,.83,.071,.72,axis="y")
        canopy(a,.045,-.40,1.48,.41,.07,.49,a.sheet)
        for i in range(3):
            x=-.39+i*.31
            profile_z("Collar, culet and rounded hammered cuirass",
                      [(.107,.175),(.123,.228),(.148,.384),(.106,.427),(.061,.450)],
                      a.iron,center=(x,-.425),sides=8,cap=True)
            box("Cuirass stand",(x,-.42,.141),(.063,.064,.16),a.wood,bevel=0)
        a.chimney(-.41,.32,.76,.179,.58)
        a.flag(.59,-.44,.98,.259,.361)
    elif role=="blacksmith":
        a.hall(-.12*w,.10*d,w*.58,d*.44,.07,.66)
        # Separate actual hearths feed the two draughts. The clear span of
        # pitched roof between them keeps both flues legible from the street.
        a.chimney(-.84,-.01,.64,.37,1.43)
        roofer.flue(a,-.84,-.01,2.10,.149,.69)
        a.chimney(.22,.78,.66,.31,1.04)
        roofer.flue(a,.22,.78,1.73,.118,.31)
        canopy(a,.22*w,-.10*d,w*.35,d*.40,.069,.59,a.sheet)
        box("Oak block below the smith's anvil",(.53,-.56,.22),(.36,.31,.31),a.oak,bevel=.027)
        mesh("Forged anvil and horn",[(xx,yy,zz) for yy in (-.66,-.46) for xx,zz in
             ((.31,.37),(.67,.37),(.66,.48),(.83,.55),(.28,.55),(.35,.47))],
             [(0,1,2,3,4,5),(11,10,9,8,7,6)]+[(i,(i+1)%6,(i+1)%6+6,i+6) for i in range(6)],a.iron)
        stock(a,-.35,-.86,.78,bars=True)
        a.flag(-.32*w,-.22*d,.94,.34,.44)
    elif role=="steam_foundry":
        # Legacy common visual key. No engine or boiler: an Alpine hammer mill
        # is run from an overshot wheel and a timber headrace.
        a.hall(-.09*w,.10*d,.65*w,.42*d,.071,.78,stone=True)
        wheel(a,-.14*w,-.135*d,.65,.54,paddles=True)
        for side in (-1,1):
            box("Plank-sided headrace",(-.255*w,-.138*d+side*.108,1.19),
                (.93,.051,.13),a.wood,bevel=.005)
        canopy(a,.25*w,-.15*d,.31*w,.31*d,.072,.70,a.sheet)
        a.chimney(.10*w,.16*d,.82,.27,.84)
        stock(a,.13,-.33*d,.85,bars=True)
        a.flag(.32*w,-.30*d,.95,.36,.48)
    elif role=="arsenal":
        a.hall(0,.18*d,w*.78,d*.38,.075,.84,stone=True,braces=4)
        a.opening(0,-.015*d-.02,.074,.56,.63,stone=True)
        a.chimney(.234*w,.237*d,.754,.275,.754)
        for s in (-1,1):
            canopy(a,s*w*.25,-.17*d,.30*w,.30*d,.07,.56,a.sheet)
            stock(a,s*w*.25,-.20*d,.58,bars=True)
        a.flag(.15,-.29*d,1.02,.37,.48)
    else:
        # Unroofed erection yard: twin trestles and a suspended unfinished
        # wheel dominate the skyline. The low tool crib sits behind the gantry.
        a.hall(-.65,.77,.98,.58,.073,.40,roof=a.sheet)
        for yy in (-.40,.29):
            for foot in (-.84,.92):
                beam("Open lifting trestle",(foot,yy,.088),(-.08,yy,2.02),
                     .16,.16,a.wood,bevel=.007)
            box("Trestle spreader",(.03,yy,.38),(1.53,.15,.11),a.oak,bevel=.004)
        # Slew the beam diagonally across the lot. Its head clears the crib
        # and the crown; the return on the hook hangs free of the open A-frame.
        beam("Long diagonal lifting jib",(-.89,-.76,1.39),(1.30,1.18,3.03),
             .228,.218,a.wood,bevel=.008)
        beam("Iron strap across the trestle crowns",(-.08,-.50,1.96),(-.08,.38,1.96),
             .18,.18,a.iron,bevel=.005)
        roofer.pulley(a,1.27,1.15,2.94,.172)
        beam("Underslung oak jib strut",(-.08,-.03,1.33),(.98,.88,2.76),
             .135,.14,a.oak,bevel=0)
        tube("Tarred fall of the crane",[(1.27,1.15,2.97),(1.27,1.15,1.96)],.051,a.dark,sides=6)
        tube("Open wrought lifting hook",[(1.27,1.15,2.00),(1.28,1.15,1.87),
             (1.22,1.09,1.73),(1.09,.96,1.70),(.99,.86,1.81),(1.01,.88,1.94)],.074,a.iron,sides=7)
        for xx in (.72,1.08):
            box("Oak wheel chock",(xx,-.19,.15),(.13,.25,.17),a.oak,bevel=.008)
        wheel(a,.91,-.19,.44,.33)
        wheel(a,-.47,-.67,.60,.52)
        stock(a,.03,-1.03,1.19)
        a.flag(-.98,-.46,1.03,.34,.47)


def farmyard(a,role):
    w,d=a.w,a.d
    if role=="farm":
        earth=material("earth_rammed")
        straw=material("thatch_straw")
        box("Cultivated plot",(-.14*w,-.025*d,.097),(.64*w,.83*d,.075),earth,bevel=.017)
        for i in range(7):
            x=-.405*w+i*w*.090
            # Three long irregular ribbons per row read as standing grain at 24px.
            points=[(x+dx,-.395*d+j*d*.192,.139+h) for j,h in enumerate((.13,.17,.14,.19,.13))
                    for dx in (-.042,.042)]
            points.extend((xx+.026,yy,zz-.096) for xx,yy,zz in points[:10])
            mesh("Winter grain in drilled rows",points,
                 [(j,j+1,j+3,j+2) for j in (0,2,4,6)]+[(j+10,j,j+2,j+12) for j in (0,2,4,6,1,3,5,7)],straw)
        canopy(a,.29*w,.18*d,.32*w,.35*d,.07,.47,a.slate)
        for j in range(2):
            profile_z("Tied straw sheaf",[(.15,.07),(.17,.19),(.11,.30),(.14,.46)],
                      straw,center=(.29*w,-.14*d+j*.37),sides=8,cap=True)
        a.flag(.29*w,-.28*d,.72,.29,.37)
    elif role=="granary":
        # Raised grain loft with daylight under the sill and three mushroom staddles.
        for sx in (-1,1):
            for sy in (-1,1):
                x,y=sx*.51,.14+sy*.39
                profile_z("Granary staddle cap",[(.113,.060),(.087,.25),(.149,.26),(.143,.31)],
                          a.cut,center=(x,y),sides=8,cap=True)
        a.hall(0,.14,1.43,1.00,.29,.59,roof=a.slate)
        a.opening(0,-.381,.288,.34,.42)
        for i in range(3):
            box("Open entry stair",(0,-.70+i*.096,.104+i*.047),(.41,.127,.082+i*.09),a.wood,bevel=.004)
        a.flag(.60,-.51,.77,.26,.34)
    elif role=="mill":
        a.hall(.02,.15,1.37,.96,.068,.72)
        wheel(a,-.23,-.372,.52,.44,paddles=True)
        box("Brick wheel-race lip",(-.23,-.62,.110),(1.21,.081,.126),a.kiln,bevel=.009)
        a.flag(.59,-.45,.84,.25,.36)
    elif role=="lumber_camp":
        canopy(a,0,.31,1.62,.73,.07,.56,a.sheet)
        stock(a,-.12,-.23,1.16)
        stock(a,.31,-.64,.87)
        for x in (-.48,.32):
            beam("Sawpit trestle",(x-.12,.19,.071),(x+.10,.19,.53),.085,.085,a.oak)
            beam("Sawpit trestle",(x+.12,.19,.071),(x-.10,.19,.53),.085,.085,a.oak)
        a.flag(-.59,-.48,.77,.26,.33)
    elif role=="mining_camp":
        pile=material("terrain_dry_rock")
        for x,y,r,h in ((-.34,.29,.40,.64),(.14,.45,.32,.51),(-.61,.10,.21,.33)):
            profile_z("Sloping rock round the adit",[(r,.062),(r*.91,h*.42),(r*.57,h*.83),(r*.23,h)],
                      pile,center=(x,y),sides=7,cap=True)
        a.opening(-.30,-.058,.069,.41,.39)
        crane(a,.45,.16,.89,.59)
        roofer.pulley(a,-.11,.01,.98,.11)
        for s in (-1,1):
            box("Wooden adit tramway",(-.30+s*.126,-.43,.089),(.057,.69,.051),a.wood,bevel=.005)
        a.flag(.56,-.47,.77,.26,.33)
    elif role=="market":
        a.hall(0,.23*d,.72*w,.28*d,.069,.65)
        for j,x in enumerate((-.27*w,.015*w,.285*w)):
            canopy(a,x,-.15*d,.25*w,.33*d,.07,.55,a.slate if j==1 else a.sheet)
            if j==1:
                # Central exchange: a broad open gallery under the octagonal
                # copper lantern, supported by the inner arcade of the stalls.
                roofer.market_pavilion(a,x,-.095*d,.84,.76)
            box("Display counter",(x,-.27*d,.226),(.22*w,.25,.312),a.wood,bevel=.008)
            for i in range(2):
                profile_z("Copper or earthenware on display",[(.055,.389),(.077,.44),(.052,.506)],
                          a.brass if j==0 else a.brick,center=(x-.110+i*.21,-.266*d),sides=8,cap=True)
        a.flag(.07*w,-.31*d,.98,.35,.42)


def barracks(a,role):
    w,d=a.w,a.d
    if role=="archery_range":
        a.hall(-.20*w,.20*d,.48*w,.30*d,.07,.52,roof=a.slate)
        for j in range(3):
            x=-.24*w+j*.24*w
            beam("Target stand",(x,-.14*d,.065),(x,-.10*d,.60),.074,.065,a.wood,bevel=.005)
            for k,(r,mat) in enumerate(((.226,material("thatch_straw")),(.112,a.dark),(.049,a.brick))):
                rad=[(x+r*cos(i*tau/12),-.115*d-.014*k,.50+r*sin(i*tau/12)) for i in range(12)]
                mesh("Concentric straw butt face",rad,[tuple(range(12))],mat)
        a.flag(.30*w,-.27*d,.82,.32,.41)
    elif role=="barracks":
        for s in (-1,1):
            a.hall(s*.22*w,.095*d,w*.31,d*.62,.07,.60,axis="y")
            a.opening(s*.22*w,-.216*d-.02,.073,.27,.39)
        for i in range(3):
            box("Fired-brick drill-yard paving",(0,-.21*d+i*.39,.078),(.36,.27,.034),a.kiln,bevel=.009)
        a.flag(0,-.28*d,.92,.36,.47)
    elif role=="stable":
        from mathutils import Matrix
        from villagers.mounted_workwear import load_horse, reduce
        # A single long slate roof leaves the front two thirds clear.
        # Horse bodies are static instances of horse-base, not symbolic heads.
        straw=material("thatch_straw")
        canopy(a,0,.82,2.55,.65,.07,.83,a.slate)
        box("Rear windbreak of the open shelter",(0,1.12,.428),(2.51,.076,.70),a.wood,bevel=.004)
        bare,_,_=load_horse(True)
        reduce(bare,820)
        pair=bare.copy()
        pair.data=bare.data.copy()
        import bpy
        bpy.context.collection.objects.link(pair)
        for horse,x,y,heading in ((bare,-.67,-.17,-.71),(pair,.52,-.09,.49)):
            rotation=Matrix.Rotation(heading,4,'Z')
            horse.data.transform(rotation @ Matrix.Scale(1.18,4))
            floor=min(v.co.z for v in horse.data.vertices)
            horse.data.transform(Matrix.Translation((x,y,.063-floor)))
        for x in (-1.26,.00,1.26):
            for y in (-.98,.46):
                box("Square paddock post",(x,y,.316),(.086,.09,.50),a.oak,bevel=.008)
            for z in (.223,.431):
                box("Open rails beside the horses",(x,-.26,z),(.054,1.50,.061),a.wood,bevel=.004)
        for x in (-.64,.63):
            box("Oak manger set into the gate",(x,-1.02,.264),(1.09,.22,.236),a.oak,bevel=.012)
            box("Fresh hay at the manger lip",(x,-1.02,.394),(.98,.17,.054),straw,bevel=.010)
        a.flag(1.01,-.88,.89,.295,.392)
    else:
        for x,y,sz in ((-.37,.22,.73),(.32,.32,.67)):
            gable("Pitched field-store lean-to",(x,y),sz,sz*.84,.118,.51,a.sheet,axis="y")
            beam("Ridge pole",(x,y-sz*.51,.605),(x,y+sz*.51,.605),.050,.057,a.oak,bevel=.003)
            for sign in (-1,1):
                box("Black iron edge of the lean-to",(x+sign*sz*.42,y,.111),(.035,sz,.043),a.iron,bevel=0)
        roofer.vane(a,-.37,.37,.60,.129)
        for x in (-.42,.41):
            box("Folded camp footlocker",(x,-.40,.151),(.44,.27,.16),a.wood,bevel=.011)
        a.flag(0,-.37,.85,.26,.37)


def landing(a,role):
    w,d=a.w,a.d
    if role=="dock":
        # Overhanging deck with visible piles; two narrow working fingers.
        for i in range(9):
            box("Oak quay deck board",(w*(i-4)*.099,.11*d,.244),(.092*w,.43*d,.064),a.wood,bevel=.005)
        for s in (-1,1):
            x=s*.27*w
            for i in range(5):
                y=-.17*d-i*.117
                box("Jetty cross-board",(x,y,.231),(.42,.109,.067),a.wood,bevel=.004)
            for y in (-.33*d,.23*d):
                box("Mooring pile",(x,y,.238),(.13,.15,.37),a.oak,bevel=.015)
        crane(a,.21*w,.13*d,1.08,.66)
        roofer.pulley(a,.21*w-.63,.13*d-.16,1.17,.126)
        canopy(a,-.22*w,.18*d,.35*w,.24*d,.257,.51,a.sheet)
        a.flag(-.27*w,-.13*d,.91,.33,.43)
    else:
        # Common freight interchange: balks and broad wooden turn-table, no iron rails.
        a.hall(-.12*w,.20*d,.60*w,.32*d,.07,.62,roof=a.sheet)
        for j in range(7):
            box("Cross sleeper",((j-3)*.123*w,-.13*d,.10),(.090,.66,.07),a.oak,bevel=0)
        for s in (-1,1):
            box("Hardwood cartway runner",(0,-.13*d+s*.136,.157),(.88*w,.075,.064),a.wood,bevel=.006)
        profile_z("Plank turning stage",[(.33,.164),(.33,.215)],a.wood,center=(-.22*w,-.13*d),
                  sides=12,cap=True)
        crane(a,.25*w,.06*d,1.01,.59)
        stock(a,.14,-.32*d,1.15)
        a.flag(-.31*w,-.31*d,.91,.37,.46)


def yard(a,role):
    if role in {"guild_armory","blacksmith","arsenal","steam_foundry","siege_workshop"}:
        forge(a,role)
    elif role in {"farm","granary","market","lumber_camp","mining_camp","mill"}:
        farmyard(a,role)
    elif role in {"dock","iron_rail_depot"}:
        landing(a,role)
    else:
        barracks(a,role)
