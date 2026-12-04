"""Aegis landing lighter, oared galley, fire ship and earthenware-laden raft."""

from math import cos, pi, sin, tau

from building_fittings import team_cloth
from mesh import mesh, plain, profile_z, tube
from task264_galleon import BRONZE, DECK, IRON, LINEN, OAK, bar, board, canvas, spar

MOVES = {
    "transport_ship": {
        "idle":"The empty lighter rocks with its ramp raised.",
        "walk":"The helmsman steers with the stern blade and the burgee lifts.",
        "gather":"Lower the bow ramp to receive passengers.",
        "build":"Work the landing ramp alongside the quay.",
        "attack":"The unarmed lighter turns away with its ramp raised.",
        "death":"The broad deck lists and the lighter settles under.",
    },
    "war_galley": {
        "idle":"The fighting platform rides above the water; the oars rest.",
        "walk":"Four banks of oars drive the galley and the short sail takes the wind.",
        "gather":"Hold station with the oars shipped.",
        "build":"The galley lies alongside with its pennant stirring.",
        "attack":"The bow fitting recoils toward the stern and the longship rocks back.",
        "death":"The shield rail heels into the water and the mast goes down.",
    },
    "fire_ship": {
        "idle":"The bronze animal head nods above the foredeck.",
        "walk":"The oars pull and the sheltered steering station follows the swell.",
        "gather":"Hold station with the bronze head at rest.",
        "build":"Lie alongside with the stern flag moving in the breeze.",
        "attack":"The raised figurehead dips and kicks back across the foredeck.",
        "death":"The bow falls, then the little ship rolls below the surface.",
    },
    "demolition_raft": {
        "idle":"The earthenware jars sway gently in their cradles.",
        "walk":"The low planked raft advances under its small stern flag.",
        "gather":"The cargo rocks as the raft holds station.",
        "build":"The cargo raft bobs beside the quay.",
        "attack":"The raft makes its short rush and the jars jolt together.",
        "death":"The raft rolls over with its cargo and goes under.",
    },
}


def strip(name, rows, surface):
    m=len(rows[0])
    verts=[v for row in rows for v in row]
    faces=[tuple(reversed(range(m))),tuple(range(len(verts)-m,len(verts)))]
    for j in range(0,len(verts)-m,m):
        faces.extend((j+i,j+(i+1)%m,j+(i+1)%m+m,j+i+m) for i in range(m))
    return mesh(name,verts,faces,surface)


def planked_body(stations, depth):
    hull=[]
    deck=[]
    for y,w,z in stations:
        section=((-1,.92*z),(-.97,.035),(-.71,-depth*.58),(-.30,-depth),
                 (.30,-depth),(.71,-depth*.58),(.97,.035),(1,.92*z),(.968,z),(-.968,z))
        hull.append([(u*w,y,v) for u,v in section])
        deck.append([(-.96*w,y,z),(-.96*w,y,z+.008),(0,y,z+.022),
                     (.96*w,y,z+.008),(.96*w,y,z)])
    strip("Clinker-built oak sides and shallow keel",hull,OAK)
    strip("Cambered top of the planked deck",deck,DECK)
    for s in (-1,1):
        for tier in (.48,.97):
            rows=[]
            for y,w,z in stations:
                x=s*w
                h=z*tier
                rows.append([(x-s*.011,y,h-.013),(x+s*.014,y,h-.013),
                             (x+s*.014,y,h+.013),(x-s*.011,y,h+.013)])
            strip("Rubbing strake above water",rows,DECK)


def flag(x,y,top,length,height):
    # A fork cuts all the way into the fly; the two tails remain distinct in side view.
    ratios=((0,0),(0,1),(.56,1.02),(1,.94),(.72,.53),(.99,.16),(.49,.09))
    verts=[(x+thick+length*(.12*u+.09*sin(pi*u)),y+length*u,
            top-height*(1-v)-.06*length*u) for thick in (-.003,.003) for u,v in ratios]
    n=len(ratios)
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    return ("Flag",(x,y,top),[mesh("Forked field-colour burgee",verts,faces,team_cloth())])


def helm(y,z):
    outline=((y-.026,z+.12),(y+.048,z+.13),(y+.125,.012),(y+.17,-.079),(y+.029,-.105),(y-.016,-.03))
    rudder=strip("Steering blade on the afterpost",
                 [[(x,cy,h) for cy,h in outline] for x in (-.028,.028)],OAK)
    tiller=bar("Steersman's tiller",(0,y,z+.10),(.115,y-.29,z+.185),.038,.044,DECK)
    return ("Helm",(0,y,z),[rudder,tiller])


def oar(side,index,y,lock_x,lock_z,reach):
    pivot=(side*lock_x,y,lock_z)
    def at(t,across=0,vertical=0):
        return (side*(lock_x+t*reach),y+.22*t+across,lock_z-.269*t+vertical)
    shank=spar("Ash sweep from rowlock to loom",at(-.20),at(.78),.019,.015,DECK,sides=6)
    rows=[]
    for t,w in ((.66,.018),(.76,.047),(.94,.071),(1,.056)):
        rows.append([at(t,-w,-.014),at(t,w,-.014),at(t,w,.014),at(t,-w,.014)])
    blade=strip("Broad copper-tipped oar blade",rows,DECK)
    side_name="R" if side>0 else "L"
    return (f"Oar{side_name}{index}",pivot,[shank,blade])


def coaming(x,y,w,d,z):
    for side in (-1,1):
        bar("Rim of open cargo well",(x+side*w/2,y-d/2,z),(x+side*w/2,y+d/2,z),.042,.061)
        bar("End board on open well",(x-w/2,y+side*d/2,z),(x+w/2,y+side*d/2,z),.043,.051)


def transport_ship():
    # Broad square ends and a very low open working deck, without a central mast.
    stations=((-1.08,.338,.194),(-.95,.417,.213),(-.65,.503,.209),(-.26,.548,.197),
              (.34,.544,.188),(.74,.496,.214),(.99,.408,.275),(1.09,.338,.299))
    planked_body(stations,.092)
    coaming(0,-.09,.77,.87,.219)
    for x in (-.26,-.13,0,.13,.26):
        board("Worn passenger deck in the well",(x,-.072,.223),(.102,.791,.019),DECK)
    for s in (-1,1):
        for y,w in ((-.83,.431),(-.22,.525),(.40,.513),(.82,.438)):
            bar("Oak row stanchion on the low bulwark",(s*w,y,.195),(s*w,y,.362),.049)
        for a,b in (((.431,-.83),(.525,-.22)),((.525,-.22),(.513,.40)),((.513,.40),(.438,.82))):
            bar("Long guard rail",(s*a[0],a[1],.346),(s*b[0],b[1],.346),.046,.047,DECK)
    # A raised bow ramp on two fixed hinge cheeks leaves an uninterrupted landing in its middle.
    pivot=(0,-.969,.219)
    ramp=[]
    def rt(x,t,dz=0):
        return (x,pivot[1]-.30*t,pivot[2]+.52*t+dz)
    for i in range(7):
        x=(i-3)*.091
        ramp.append(bar("Riven loading ramp plank",rt(x,0),rt(x,1),.087,.044,DECK))
    for f in (.21,.50,.81):
        ramp.append(bar("Cross cleat on the landing ramp",rt(-.317,f,.031),rt(.317,f,.031),.045,.038))
    for s in (-1,1):
        board("Iron hinge cheek",(s*.342,-.965,.263),(.077,.121,.16),IRON)
    # Arched linen awning covers only the steersman's bench at the stern.
    for s in (-1,1):
        for y in (.47,.91):
            bar("Support of the stern awning",(s*.315,y,.217),(s*.315,y,.703),.049)
    rows=[]
    for y in (.394,.55,.75,.98):
        rows.append([(.36*u,y,.706+.157*(1-u*u)-.022*sin(pi*(y-.394)/.586))
                     for u in (-1,-.68,-.34,0,.34,.68,1)])
    # The galleon canvas thickens along Y; use cross-sections for this horizontal arched cloth.
    cover=strip("Low covered bench at the stern",
                [row+[(x,y,z-.027) for x,y,z in reversed(row)] for row in rows],LINEN)
    cover.data.materials.append(team_cloth())
    for poly in cover.data.polygons:
        if .213<abs(poly.center.x)<.349:
            poly.material_index=1
    board("Stern seat",(0,.72,.342),(.57,.20,.064),OAK)
    spar("Burgee staff at the aft rail",(-.27,.88,.328),(-.27,.88,.99),.024,.015,DECK)
    return [("Ramp",pivot,ramp),helm(1.055,.28),flag(-.27,.88,.97,.265,.145)]


def shield(side,y,x,z):
    shape=((-1,.65),(-.93,.98),(1,.90),(.93,-.05),(.54,-.65),(0,-1.08),(-.79,-.48))
    rows=[[(side*(x+t),y+u*.106,z+v*.126) for u,v in shape] for t in (0,.025)]
    strip("Hanging heater shield",rows,team_cloth())
    bar("Bright shield spine",(side*(x+.032),y,z-.095),(side*(x+.032),y,z+.080),
        .018,.019,BRONZE)


def war_galley():
    stations=((-1.28,.025,.390),(-1.14,.19,.358),(-.91,.326,.303),(-.57,.392,.250),
              (-.23,.423,.228),(.19,.432,.234),(.59,.409,.259),(.94,.328,.309),
              (1.12,.205,.354),(1.22,.081,.383))
    planked_body(stations,.114)
    fittings=[]
    for i,y in enumerate((-.42,-.11,.20,.51)):
        board("Rowing thwart over paired oar benches",(0,y,.295),(.706,.099,.049),DECK)
        for s in (-1,1):
            fittings.append(oar(s,i,y,.40,.298,.525))
            board("Dark gunwale rowlock",(s*.395,y,.287),(.060,.068,.070),IRON)
            shield(s,y+.093,.405,.306)
    # A broad raised forecastle has open space below its gallery and forked wings above the rail.
    for s in (-1,1):
        bar("Turned post to the fighting gallery",(s*.23,-1.00,.32),(s*.30,-1.0,.669),.085)
        bar("Knee under the projecting fighting deck",(s*.29,-.69,.28),(s*.29,-.93,.64),.081)
        board("Painted gallery half-wall",(s*.314,-.860,.715),(.063,.51,.14),team_cloth())
    board("Forecastle fighting deck",(0,-.859,.634),(.685,.553,.085),OAK)
    board("Deck cap to the open gallery",(0,-.859,.674),(.718,.57,.045),DECK)
    pivot=(0,-.861,.766)
    board("Fixed escutcheon base",(0,-.86,.759),(.203,.196,.155),BRONZE)
    crest=[spar("Short projecting crest on the fighting deck",(0,-.66,.83),(0,-1.37,.939),
                .078,.038,OAK,sides=8)]
    for s in (-1,1):
        crest.append(tube("Swept hardwood wing of the heraldic bow",[(0,-1.00,.931),(s*.165,-.982,1.024),
                          (s*.327,-.892,1.103),(s*.435,-.715,1.149)],.046,DECK,sides=7))
        crest.append(spar("Bronze horn tip",(s*.423,-.738,1.143),(s*.465,-.686,1.232),.042,.015,BRONZE,sides=7))
    fittings.append(("BowRig",pivot,crest))
    # The short, furled square canvas leaves the high bow emblem and the row of shields legible.
    mast_y=.42
    spar("Raked after mast",(0,mast_y,.262),(0,.48,1.22),.044,.023)
    top=1.09
    sail=[]
    for v in (0,.25,.66,1):
        sail.append([(u*.433,mast_y-.033-.094*(1-u*u)*sin(pi*v)+.085*u,
                      .735+.355*v-.044*(1-u*u)*(1-v)) for u in (-1,-.67,-.33,0,.33,.67,1)])
    canvas_obj=canvas("Reefed square sail behind the oar bank",sail,[i in (1,4) for j in range(3) for i in range(6)])
    yard=spar("Tapered galley yard",(-.478,mast_y-.092,top),(.478,mast_y+.089,top),.029,.017)
    fittings.extend((("Sail",(0,mast_y,top),[yard,canvas_obj]),flag(0,.48,1.208,.36,.15),helm(1.20,.35)))
    return fittings


def fire_ship():
    stations=((-1.12,.063,.414),(-.97,.238,.396),(-.75,.351,.345),(-.48,.416,.296),
              (-.09,.46,.262),(.34,.449,.267),(.67,.402,.298),(.92,.303,.329),
              (1.04,.179,.353))
    planked_body(stations,.105)
    # A low plated canopy and an upturned, hollow-looking bronze muzzle make a long-short profile.
    iron=plain("Weathered dark metal on the low rowing shelter",(.073,.076,.067),.68,.38)
    for s in (-1,1):
        for y in (-.24,.29,.70):
            bar("Short post under the plated hood",(s*.316,y,.258),(s*.316,y,.483),.059)
    for a,b in ((-.32,-.073),(-.057,.197),(.213,.474),(.49,.75)):
        rows=[]
        for y in (a,b):
            arch=[(u*.36,y,.477+.158*(1-u*u)) for u in (-1,-.67,-.30,0,.30,.67,1)]
            rows.append(arch+[(x,y,z-.029) for x,y,z in reversed(arch)])
        plate=strip("Lapped rain plate over the rowing shelter",rows,iron)
        plate.data.materials.append(team_cloth())
        for face in plate.data.polygons:
            if abs(face.center.x)>.235:
                face.material_index=1
        tube("Bright folded leading edge",rows[0][:7],.011,BRONZE,sides=5)
    board("Foredeck of the figurehead",(0,-.665,.387),(.577,.519,.114),OAK)
    for s in (-1,1):
        outline=((-.80,.40),(-.73,.68),(-.58,.77),(-.48,.67),(-.40,.43))
        strip("Rounded cheek of the bronze mounting", [[(s*.124+dx,y,z) for y,z in outline]
              for dx in (-.030,.030)],OAK)
        board("Small livery plate under the figurehead",(s*.188,-.617,.520),(.039,.203,.148),team_cloth())
    pivot=(0,-.638,.682)
    stations_head=((-0.54,.067,.680,.061),(-.642,.114,.697,.110),(-.81,.106,.747,.086),
                   (-.99,.113,.823,.087),(-1.10,.142,.897,.113),(-1.225,.159,.93,.125),
                   (-1.302,.162,.945,.134),(-1.330,.150,.947,.128))
    rows=[[(w*cos(tau*i/12),y,z+h*sin(tau*i/12)) for i in range(12)] for y,w,z,h in stations_head]
    head=[strip("Stylised cast sea-griffin nozzle",rows,BRONZE)]
    # The dark recessed face is solid; all detailing is sculpted into the outside silhouette.
    mouth=[[(rx*cos(tau*i/12),y,.947+rz*sin(tau*i/12)) for i in range(12)]
           for rx,rz,y in ((.153,.130,-1.329),(.155,.132,-1.363),(.116,.087,-1.363),(.113,.085,-1.349))]
    lip=strip("Flared copper mouth with shadowed center",mouth,BRONZE)
    shade=plain("Inky shadow in the griffin's mouth",(.013,.012,.009),.93)
    lip.data.materials.append(shade)
    lip.data.polygons[1].material_index=1
    # The annular front and the inner bevel are blackened; the outside retains its copper patina.
    for face in lip.data.polygons[14:]:
        face.material_index=1
    head.append(lip)
    for s in (-1,1):
        head.append(spar("Swept ear of the bronze griffin",(s*.096,-1.168,1.006),
                         (s*.12,-1.024,1.181),.048,.008,BRONZE,sides=6))
        head.append(spar("Etched light eye on the bronze cheek",(s*.124,-1.187,.962),
                         (s*.149,-1.187,.962),.030,.024,DECK,sides=8))
    fittings=[("Nozzle",pivot,head)]
    for s in (-1,1):
        for i,y in enumerate((-.13,.43)):
            fittings.append(oar(s,i,y,.412,.279,.36))
    spar("Low staff at steering station",(.14,.82,.34),(.14,.82,.873),.027,.014,DECK)
    fittings.extend((flag(.14,.82,.862,.249,.138),helm(1.016,.301)))
    return fittings


def pot(x,y,r,height,clay):
    base=.173
    # Distinct feet, bellies, shoulders and necks read even with no texture at sprite scale.
    form=((.52,0),(.61,.06),(.64,.13),(.89,.28),(1,.50),(.982,.59),
          (.87,.71),(.49,.84),(.43,.91),(.57,.93),(.57,.987),(.45,1))
    pieces=[profile_z("Thrown earthenware fire jar",[(r*u,base+height*v) for u,v in form],
                      clay,center=(x,y),sides=16,cap=True)]
    cream=plain("Pale slip on the broad jar shoulder",(.464,.321,.180),.78)
    pieces.append(profile_z("Painted slip ring",[(r*.978,base+height*.588),(r*.963,base+height*.615),
                  (r*.940,base+height*.643)],cream,center=(x,y),sides=16,cap=True))
    pitch=plain("Pitch-black jar cover",(.018,.012,.010),.37,.035)
    pieces.append(profile_z("Pitch on the original stopper",[(r*.450,base+height*.980),
                  (r*.448,base+height*1.005),(r*.375,base+height*1.046),(r*.155,base+height*1.067)],
                  pitch,center=(x,y),sides=12,cap=True))
    for s in (-1,1):
        curve=[(x+s*r*u,y+.016*sin(pi*i/5),base+height*v) for i,(u,v) in enumerate(
            ((.46,.88),(.69,.94),(.95,.89),(1.08,.805),(1.04,.70),(.865,.66)))]
        pieces.append(tube("Raised handle of the storage jar",curve,r*.080,clay,sides=6))
    return pieces


def demolition_raft():
    from vessel_ember import ember_material

    # A short squared float with visible ends to its planks; leave air between the jars.
    for i in range(6):
        x=(i-2.5)*.153
        fore=-.775+.031*(abs(i-2.5)-1.5)**2
        aft=.756-.023*((i+1)%3)
        outline=((fore,.031),(fore+.085,-.082),(aft-.073,-.089),(aft,.003),
                 (aft,.101),(fore+.019,.115))
        strip("Separate hewn raft stringer", [[(x+dx,y,z) for y,z in outline] for dx in (-.073,.073)],OAK)
    for i in range(8):
        y=-.651+i*.180
        w=.448-.014*((i+1)%3)
        board("Crosswise oak deck board",(0,y,.125),(2*w,.174,.061),DECK)
    for y in (-.575,.52):
        for x in (-.388,.388):
            board("Hardware at an outside joint",(x,y,.161),(.076,.152,.021),IRON)
    ochre=plain("Salt-streaked ochre clay",(.455,.232,.113),.82)
    red=plain("Iron-red earthenware",(.383,.130,.073),.76)
    buff=plain("Unslipped pale buff clay",(.519,.350,.192),.83)
    cord=plain("Ochre twisted cord ornament",(.392,.236,.100),.89)
    tail=(.266,.497,.165)
    jars=[]
    cargo=((-.204,-.303,.185,.413,ochre,1),(.196,-.196,.174,.336,buff,1),
           (-.016,.286,.207,.541,red,-1))
    for x,y,r,h,clay,facing in cargo:
        for s in (-1,1):
            bar("Riven cradle beneath an individual jar",(x+s*r*.58,y-r*.74,.188),
                (x+s*r*.58,y+r*.74,.188),r*.30,.091)
        jars.extend(pot(x,y,r,h,clay))
        # Surface decoration follows the outside of the closed jar and stays inside the raft profile.
        drape=[(x+r*u,y+facing*r*v,.173+h*z) for u,v,z in
               ((.31,.39,.98),(.39,.32,.86),(.75,.54,.68),(.82,.60,.50),
                (.69,.58,.28),(.47,.41,.09))]
        lane=x+r*.48
        drape.append((lane,y+r*.59,.166))
        if y<0:
            drape.extend(((lane,.176,.164),(lane,.414,.164)))
        drape.extend(((tail[0]-.062,.469,.165),tail))
        jars.append(tube("Braided sternward cord beside jar lip",drape,.0175,cord,sides=6))
    tufts=(.290,.505,.218)
    jars.append(tube("Short dark tassel at the stern ornament",
                     [tail,(.282,.505,.182),tufts],.023,OAK,sides=7))
    glow=ember_material()
    for x,y,z,r in ((*tufts,.030),(.307,.507,.254,.012),(.312,.511,.288,.008)):
        verts=[(x-r,y,z),(x,y-r,z),(x+r,y,z),(x,y+r,z),(x,y,z+r*1.65),(x,y,z-r)]
        faces=[(j,(j+1)%4,4) for j in range(4)]+[((j+1)%4,j,5) for j in range(4)]
        jars.append(mesh("Glowing fleck at the stern",verts,faces,glow))
    for side in (-1,1):
        board("Narrow painted side rail",(side*.438,.01,.180),(.051,1.29,.080),team_cloth())
    staff=(.316,.514)
    spar("Low cargo burgee staff",(*staff,.158),(*staff,.579),.019,.013,DECK,sides=6)
    return [("Cargo",(0,.001,.190),jars),flag(*staff,.567,.224,.119)]


BUILDERS = {"transport_ship":transport_ship,"war_galley":war_galley,
            "fire_ship":fire_ship,"demolition_raft":demolition_raft}


def build(key):
    return BUILDERS[key]()
