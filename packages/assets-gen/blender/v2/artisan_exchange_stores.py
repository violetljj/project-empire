"""Raised threshing floors, weather-tight silos and unloading platforms."""
from math import cos, sin, tau

from artisan_exchange_goods import Exchange, apron, jug, sack, turned
from artisan_exchange_roofs import roof
from artisan_production_yards import block, drum_y, guild_cloth, spar
from mesh import material, mesh, tube


def steps(a,x,y,z,n,w):
    for i in range(n):
        h=.057+(z-.057)*(i+1)/n
        block("Approach tread",(x,y+.131*i,(h+.043)/2),(w,.15,h-.041),
              a.oak if a.style not in ("meso_sun","byzantine_med") else a.stone,.008)


def tackles(a,x,y,top):
    # A projecting, knee-braced timber takes the full weight of a tied sack.
    # Show the return strand going back through the doorway, not into space.
    block("Lifting beam",(x,y+.289,top),(.094,.806,.091),a.oak,.008)
    spar((x,y+.428,top-.371),(x,y+.098,top),a.oak,.069)
    drum_y("Hoist sheave",x,y,top+.062,.091,.083,a.iron,10)
    drum_y("Axle",x,y-.051,top+.062,.026,.048,a.brass,8)
    tube("Return strand",[(x-.089,y+.391,top-.619),(x-.089,y,top+.061),
         (x-.052,y,top+.146),(x+.051,y,top+.146),(x+.089,y,top+.067),
         (x+.089,y,.703)],.012,a.flax,sides=5)
    sack(a,x+.089,y,.348,.153)
    # The sling turns under the load. Its straps lie slightly forward of
    # the centre-line and follow the full girth, clear of the sack surface.
    for d in (-1,1):
        tube("Sling",[(x+.089,y,.716),(x+.089+d*.109,y-.018,.624),
             (x+.089+d*.151,y-.058,.541),(x+.089+d*.134,y-.081,.403),
             (x+.089+d*.121,y-.066,.343),(x+.089,y-.015,.34)],.013,a.dark,sides=5)
    turned("Sling belly band",x+.089,y,.475,[(.156,0),(.157,.022)],a.dark,10)


def platform(a):
    # Mushrooms of stone protect the floor against rising damp and vermin.
    if a.style=="meso_sun":
        block("Raised limestone court",(0,.15,.193),(1.552,1.244,.279),a.stone,.022)
        block("Ochre neck",(0,.15,.318),(1.6,1.237,.068),a.red)
        for i in range(7):
            block("Slab lip",(.229*(i-3),.151,.381),(.222,1.343,.064),a.stone)
    else:
        for x in (-.612,0,.612):
            for y in (-.252,.679):
                turned("Staddle",x,y,.043,[(.121,0),(.079,.219),(.155,.24),(.164,.287)],
                       a.foot,8)
            block("Plate",(x,.185,.332),(.128,1.221,.071),a.oak)
        for i in range(8):
            block("Vented deck",(0,-.372+i*.157,.383),(1.583,.152,.076),a.plank)


def screens(a):
    # Side walls ventilate below the eaves. Rear elevation gets the same
    # structural rhythm, so that a rotated map still reads as a granary.
    for d in (-1,1):
        x=d*.651
        block("Side panel",(x,.23,.807),(.073,.956,.768),a.wall)
        for y in (-.215,.231,.66):
            block("Upright",(x,y,.817),(.098,.101,.808),a.pier)
        for z in (.546,.937,1.163):
            block("Binder",(x,.223,z),(.118,1.036,.057),a.pier)
        for side in (-1,1):
            spar((x+d*.039,.219,.523),(x+d*.039,.226+side*.412,.922),a.oak,.056)
            block("Air slit",(x+d*.04,.226+side*.207,1.032),(.042,.281,.089),a.shade)
            for k in (1,2):
                block("Louvre",(x+d*.066,.226+side*.207,1.009+k*.034),
                      (.042,.299,.014),a.plank)
        block("Full back",(d*.298,.658,.817),(.617,.068,.813),a.wall)
        spar((d*.587,.708,.501),(0,.708,1.082),a.oak,.067)
        block("Ledger",(0,.702,.82+d*.346),(1.418,.064,.083),a.pier)
    block("Rear upright",(0,.731,.81),(.086,.089,.815),a.oak)
    block("Ceiling",(0,.219,1.194),(1.505,1.142,.088),a.dark)


def doorway(a):
    x=-.157
    block("Unlit interior",(x,.043,.799),(.691,.044,.792),a.shade)
    for d in (-1,1):
        block("Door reveal",(x+d*.314,-.096,.796),(.075,.284,.759),a.dark)
    sack(a,-.211,-.154,.419,.158,True)
    block("Threshold",(x,-.383,.435),(.636,.069,.044),a.oak)
    block("Wheat shelf",(x,-.067,.747),(.618,.234,.051),a.plank)
    for p in (-.33,-.123):
        sack(a,p,-.071,.771,.088)
    for dx in (-.496,.496):
        length=.152 if dx<0 else .49
        block("Store front",(-.553 if dx<0 else .411,-.22,.797),
              (length,.083,.762),a.wall)
        block("Door jamb",(x+dx*.637,-.288,.793),(.074,.129,.826),a.pier)
    # One shutter has been slid aside to throw the hatch into relief.
    for i in range(5):
        block("Sliding panel",(.058+i*.103,-.325,.789),(.10,.056,.678),
              a.oak if i%3==1 else a.plank)
    for d in (-1,1):
        block("Iron straps",(.255,-.357,.773+d*.234),(.531,.031,.051),a.iron)
    spar((.043,-.36,.532),(.477,-.36,1.016),a.dark,.049)
    block("Door runner",(0,-.295,1.172),(1.397,.135,.092),a.dark)
    block("Rafter tie",(-.474,-.364,1.146),(.442,.112,.064),a.oak)
    guild_cloth(a,-.494,-.396,1.111)


def kiln_vents(a):
    # Metalworking towns need a dry store, not another tall factory chimney.
    # Rain runs from the louvred ridge to two low, fastened sheet roofs.
    from task280_iron_materials import guild_surface
    metal=guild_surface("rust_sheet",a.work)
    slate=guild_surface("slate",a.work)
    block("Drying gallery",(0,.215,1.412),(1.406,.375,.438),a.wall)
    for d in (-1,1):
        y=.215+d*.199
        spar((0,y,1.473),(0,y+d*.447,1.189),slate,1.66,.09)
        block("Louvre recess",(0,y,1.524),(1.268,.023,.14),a.shade)
        for i in range(-4,5):
            x=i*.179
            spar((x,y,1.527),(x,y+d*.483,1.215),a.iron,.023)
            block("Slit",(x,y,1.55),(.042,.045,.152),a.iron)
        spar((0,.215,1.839),(0,.215+d*.306,1.606),metal,1.562,.075)
    block("Creased ridge",(0,.215,1.852),(1.627,.098,.094),a.iron)
    for side in (-1,1):
        x=side*.70
        v=[(x+p,y,z) for p in (-.041,.041)
           for y,z in ((-.345,1.203),(.758,1.203),(.408,1.439),(.025,1.439))]
        f=[(0,1,2,3),(4,5,6,7)]+[(i,(i+1)%4,4+(i+1)%4,4+i) for i in range(4)]
        mesh("Brick gable shoulder",v,f,a.wall)
        v=[(x+p,y,z) for p in (-.038,.038)
           for y,z in ((-.021,1.618),(.45,1.618),(.215,1.831))]
        mesh("Louvre end",v,[(0,1,2),(3,4,5),(0,3,4,1),(1,4,5,2),(2,5,3,0)],a.oak)


def loft(a):
    platform(a)
    screens(a)
    doorway(a)
    steps(a,-.164,-.826,.417,4,.546)
    if a.style=="meso_sun":
        for x in (-.676,.673):
            block("Stone jamb",(x,-.289,.811),(.154,.177,.814),a.stone)
            for z in (.492,.999):
                block("Jade inlay",(x,-.289,z),(.171,.193,.049),a.ceramic)
        sack(a,.498,-.648,.059,.18,True)
        sack(a,.195,-.621,.052,.118)
    elif a.style=="byzantine_med":
        from task285_markets import stone_arch
        stone_arch("Splayed vault",-.157,-.296,.947,.537,.207,.083,.178,a.stone)
        jug(a,.541,-.584,.056,.151,a.clay)
        jug(a,.231,-.714,.053,.117,a.ceramic)
    else:
        tackles(a,.392,-.676,1.113)
    sack(a,-.684,-.555,.051,.149)
    sack(a,-.528,-.766,.053,.114,True)
    if a.style=="ironforge_guild":
        kiln_vents(a)
    else:
        roof(a,0,.222,1.198,1.679,1.22,.569)


def outlet(a,x,y,z):
    block("Grain hatch",(x,y,z),(.279,.075,.267),a.dark)
    for i in (-1,0,1):
        block("Shutter",(x+i*.069,y-.041,z),(.062,.032,.222),a.plank)
    block("Catch",(x,y-.073,z-.051),(.251,.054,.052),a.iron)
    block("Discharge board",(x,y-.081,z-.137),(.316,.176,.038),a.oak)


def hopper(a,x,y,z):
    # Grain is visible inside the receiving hopper.
    for dx in (-.271,.271):
        block("Timber stand",(x+dx,y,z+.133),(.082,.242,.268),a.oak)
    for d in (-1,1):
        block("Hopper side",(x,y+d*.142,z+.24),(.705,.039,.23),a.oak)
        block("Hopper end",(x+d*.342,y,z+.239),(.055,.333,.253),a.plank)
    v=[(x+u*.304,y+t*.129,z+.316) for u,t in ((-1,-1),(1,-1),(1,1),(-1,1))]
    v.extend([(x-.148,y,z+.387),(x+.186,y,z+.414)])
    mesh("Freshly threshed grain",v,[(0,1,2,3),(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)],a.honey)
    for i in range(9):
        u=x+(i-4)*.048
        t=y-.037+.031*cos(7*i)
        h=z+.328+.007*sin(27*i)+i*.002
        turned("Loose corn",u,t,h,[(.034,0),(.026,.055),(.004,.072)],a.flax,5)


def tile_cap(a,x,y,z,r,tile):
    # A four-lobed sweep to the ceramic eaves: the corner rolls follow
    # the actual curved cap all the way to the little gilt terminal.
    rings=((1.083,-.114),(1.287,-.046),(1.334,.052),(.993,.156),
           (.673,.331),(.401,.604),(.15,1.102))
    def point(i,level):
        u,h=rings[level]
        angle=tau*i/16
        k=cos(4*angle)*.5+.5
        m=k*max(0,1-level*.172)
        return (x+r*u*cos(angle)*(1+.062*m), y+r*u*sin(angle)*(1+.062*m), z+r*(h+.311*m))
    vertices=[point(i,j) for j in range(len(rings)) for i in range(16)]
    faces=[tuple(range(16)),tuple(range(96,112))]
    faces.extend((j*16+i,j*16+(i+1)%16,j*16+16+(i+1)%16,j*16+16+i)
                 for j in range(6) for i in range(16))
    mesh("Lifted eaves",vertices,faces,tile)
    for i in range(0,16,2):
        tube("Roll tile",[point(i,j) for j in range(2,7)],.026,tile,sides=6)
    turned("Lacquered collar",x,y,z-.061,[(r*1.021,0),(r*1.113,.052)],a.red,16)
    turned("Lotus bud",x,y,z+r*1.05,[(.048,0),(.076,.035),(.053,.085),(.018,.139)],a.brass,8)


def raised_bins(a):
    east=a.style=="east_asia"
    tile=material("tile_blue_gray") if east else a.wall
    for x,y,r,h in ((-.421,.248,.361,1.326),(.419,.374,.347,1.056)):
        if not east:
            h-=.14
            for side in (-1,1):
                u=x+side*r*.597
                tube("Runner",[(u,y-.537,.182),(u,y-.397,.086),
                     (u,y+.351,.086),(u,y+.472,.144)],.051,a.dark,sides=5)
        for j in range(4):
            u=x+(-1)**j*r*.613
            v=y+(1 if j>1 else -1)*r*.538
            turned("Damp barrier",u,v,.049,[(.074,0),(.064,.162),(.102,.189),(.093,.221)],
                   a.foot if east else a.oak,7)
        turned("Footing",x,y,.261,[(r*1.069,0),(r*1.109,.069)],a.oak,12)
        turned("Woven willow sides",x,y,.287,[(r*.948,0),(r,.168),(r,h-.422),(r*.992,h-.275)],
               a.thatch if east else a.oak,12)
        for level in (.423,h-.145):
            turned("Tension hoop",x,y,level,[(r*1.024,0),(r*1.024,.055)],a.pier,12)
        for j in range(10):
            angle=tau*j/10
            u=x+cos(angle)*r
            v=y+sin(angle)*r
            spar((u,v,.319),(u,v,h+.012),a.dark,.032)
        outlet(a,x,y-r,.611)
        # Pitch, overhang and treatment of the conical cap are local to the crop.
        if east:
            tile_cap(a,x,y,h,r,tile)
            continue
        contour=[(1.118,-.054),(1.143,.121),(.927,.379),(.72,.587),(.339,.751)]
        turned("Bin cap",x,y,h,[(r*u,r*t) for u,t in contour],tile,16)
        for j in range(8):
            angle=tau*j/8
            tube("Roof seams",[(x+r*u*cos(angle),y+r*u*sin(angle),h+r*v) for u,v in contour[1:]],
                 .014,a.clay,sides=5)
        for radius,height in contour[:2]:
            turned("Lip",x,y,h+height*r,[(r*radius+.011,0),(r*radius+.011,.028)],a.pier,16)
        top=h+r*contour[-1][1]
        turned("Finial",x,y,top-.013,[(.117,0),(.117,.054),(.031,.11)],a.dark,9)
    hopper(a,-.418,-.562,.058)
    sack(a,.219,-.576,.052,.165)
    sack(a,.551,-.594,.049,.131,True)
    block("Grain tally",(.612,-.245,.59),(.062,.065,1.098),a.pier)
    guild_cloth(a,.612,-.282,1.032)


def adobe(a):
    for x,y,r,h in ((-.447,.347,.379,1.604),(.417,.367,.365,1.209),(-.511,-.412,.271,.849)):
        contour=[(.917,.044),(1,.153),(.981,.472),(.833,.779),(.708,.890),(.452,.969),(.451,1)]
        turned("Mud-brick silo",x,y,0,[(r*u,h*v) for u,v in contour],a.sand,14)
        for u,t,paint in ((1.01,.21,a.lime),(.853,.773,a.lime),(.821,.812,a.red)):
            turned("Lime wash",x,y,h*t,[(r*u,0),(r*(u-.011),.062)],paint,14)
        turned("Hatch lip",x,y,h-.026,[(r*.5,0),(r*.54,.089),(r*.35,.089),
               (r*.35,.061)],a.lime,14)
        turned("Sealed granary",x,y,h+.05,[(r*.411,0),(r*.418,.034)],a.oak,12)
        block("Lift grip",(x,y,h+.103),(.154,.051,.049),a.dark)
        outlet(a,x,y-r*.97,.416 if h>1 else .284)
    # An inclined loading ladder leans against the taller jar.
    for x in (-.212,-.05):
        spar((x,-.436,.052),(x-.16,.172,1.716),a.oak,.045)
    for i in range(9):
        t=.113+i*.099
        y=-.436+.608*t
        z=.052+1.664*t
        spar((-.247-.16*t,y,z),(-.016-.16*t,y,z),a.plank,.034)
    block("Tally post",(.743,-.274,.549),(.058,.071,.984),a.oak)
    guild_cloth(a,.743,-.312,.936)
    hopper(a,.394,-.546,.057)
    sack(a,-.106,-.727,.052,.117,True)


def granary(style,footprint,work):
    if tuple(footprint)!=(2,2):
        raise ValueError("Grain store expects a 2x2 plot")
    a=Exchange(style,work)
    apron(a,2)
    if style in ("east_asia","steppe_nomad"):
        raised_bins(a)
    elif style=="desert_oasis":
        adobe(a)
    else:
        loft(a)
