"""Three Khanate raft silhouettes: an upturned beak, a jar and a great bow gun."""

from math import cos, pi, sin, tau

from building_fittings import team_cloth
from mesh import beam, box, mesh, plain, profile_z, tube
from steppe_nomad import FELT, PALE_WOOD, TIMBER
from task264_steppe_galley import oiled_hide, paddle
from vessel_ember import ember_material


MOVES = {
    "fire_ship": {
        "idle": "The nozzle rides high as the raft rocks.",
        "walk": "Two paddle banks row beneath the swept bow.",
        "gather": "Hold position with the oars at rest.",
        "build": "The helm trims; the awning rises and falls.",
        "attack": "The beak kicks up and the raft recoils astern.",
        "death": "Heel and settle with the raised beak last in sight.",
    },
    "demolition_raft": {
        "idle": "The stoppered clay jar rides between the hide floats.",
        "walk": "Short paddle strokes move the loaded raft ahead.",
        "gather": "Rest the paddles as the cargo sways.",
        "build": "Trim the stern sweep and hold the cargo steady.",
        "attack": "The clay load pitches and the raft kicks astern.",
        "death": "Roll and sink with the jar still aboard.",
    },
    "cannon_galleon": {
        "idle": "Rock under the felt wheelhouse; the horsehair flag stirs.",
        "walk": "Paddles sweep below the heavy foredeck.",
        "gather": "Stand off with the bow gun forward and oars still.",
        "build": "The helm trims while the flag shifts.",
        "attack": "The great bow gun slides aft and the raft recoils astern.",
        "death": "The forward gallery lists; the hull sinks.",
    },
}


def raft(length, width, depth, deck, hide):
    # The two hulls have separate curving noses and visibly cinched middle lobes.
    # Each end of the platform is narrower than the inflated skins beside it.
    rows = [(-.50,.10,.13,.65),(-.46,.49,.56,.36),(-.37,.96,.96,.04),
            (-.26,1,1,0),(-.18,.86,.86,.04),(-.11,1,.99,0),
            (.13,1,1,0),(.20,.85,.87,.025),(.28,.99,.98,.03),
            (.39,.90,.90,.105),(.46,.57,.60,.23),(.49,.14,.16,.56)]
    sides = 12
    radius = .166*width
    for side in (-1,1):
        def sample(row, angle):
            v,rx,rz,rise=row
            return (side*width*(.308-.10*v*v)+radius*rx*cos(angle),
                    length*v,depth*(.65+rise+rz*sin(angle)))
        vertices=[sample(row,tau*j/sides) for row in rows for j in range(sides)]
        faces=[(i*sides+j,(i+1)*sides+j,(i+1)*sides+(j+1)%sides,i*sides+(j+1)%sides)
               for i in range(len(rows)-1) for j in range(sides)]
        faces.extend((tuple(reversed(range(sides))),tuple(range(len(vertices)-sides,len(vertices)))))
        mesh("Lobed oxhide float",vertices,faces,hide,smooth=True)
        for k in (4,7):
            tube("Rawhide cinch around the sewn float",[sample(rows[k],tau*j/10) for j in range(11)],
                 .009,TIMBER,sides=4)
        a = .32 if side>0 else pi-.32
        tube("Raised longitudinal hide seam",[sample(row,a) for row in rows],.008,PALE_WOOD,sides=5)
    for v in (-.35,-.16,.04,.23,.38):
        y=length*v
        beam("Larch raft crossbar",(-.49*width,y,deck-.053),(.49*width,y,deck-.053),
             .068,.074,TIMBER,bevel=0)
        for side in (-1,1):
            x=side*width*.31
            tube("Diagonal leather lashing over crossbar",[(x-.035,y-.035,deck-.05),
                 (x-.009,y+.032,deck-.009),(x+.043,y+.019,deck-.040)],
                 .009,PALE_WOOD,sides=4)
    for i in range(7):
        u=(i-3)/7
        start=length*(-.432+.082*abs(u))
        end=length*(.431-.063*abs(u))
        box("Split timber slat of the raft floor",(u*.78*width,(start+end)*.5,deck),
            (width*.108,end-start,.052),PALE_WOOD if i%3 else TIMBER,bevel=0)


def marked_flag(x, y, floor, top, width, drop, team, *, broad=False):
    post=top-.073
    tube("Larch finial of the riding standard",[(x,y,floor),(x,y,post),(x+.008,y,top)],
         width*.058,TIMBER,sides=7)
    beam("Crosspiece for the mane and the clan colours",(x-width*.39,y,post),(x+width*.72,y,post),
         .021,.027,PALE_WOOD,bevel=0)
    pieces=[]
    horsehair=plain("Pale mane of the fleet standard",(.484,.365,.218),.88)
    for i in range(3):
        xx=x+width*(-.31+.15*i)
        z=post-drop*(.81+.085*(i%2))
        pieces.append(profile_z("Gathered horsehair tail",[(.010,z),(.028,z+drop*.13),
            (.024,z+drop*.35),(.012,post-.022)],horsehair,center=(xx,y),sides=7,cap=True))
    verts=[]
    cloth_left=-.34 if broad else .10
    for i in range(7):
        u=i/6
        xx=x+width*(cloth_left+(.71-cloth_left)*u)
        yy=y-.016+width*.07*sin(tau*u)
        verts.extend(((xx,yy,post-drop+drop*.19*(1-abs(2*u-1))),(xx,yy,post-.012)))
    n=len(verts)
    front=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(6)]
    edge=[*range(0,n,2),*range(n-1,0,-2)]
    faces=front+[tuple(n+j for j in reversed(f)) for f in front]
    faces.extend((a,b,n+b,n+a) for a,b in zip(edge,edge[1:]+edge[:1]))
    pieces.append(mesh("Seat-colour fleet pennant",verts+[(xx,yy+.005,z) for xx,yy,z in verts],
                       faces,team))
    return ("Flag",(x,y,post),pieces)


def paddles(length, width, deck, rows):
    groups=[]
    for i,v in enumerate(rows,1):
        for side,mark in ((-1,"L"),(1,"R")):
            pivot=(side*.44*width,v*length,deck+.058)
            groups.append(paddle(f"Oar{mark}{i}",pivot,(side*.32*width,.069*length,-.89*deck),
                                 min(.058,.052*width),PALE_WOOD))
            tube("Leather oar loop",[(pivot[0]-.017,pivot[1],deck+.022),
                 (pivot[0],pivot[1]-.014,deck+.076),(pivot[0]+.019,pivot[1]+.01,deck+.023)],
                 .007,TIMBER,sides=4)
    groups.append(paddle("Helm",(.20*width,.355*length,deck+.07),
                         (.12*width,.13*length,-.86*deck),.047*width,TIMBER))
    return groups


def cast_silhouette(name, stations, surface, sides):
    """An opaque exterior prop turning along the Y axis, with sealed ends."""
    vertices=[(width*cos(tau*i/sides),y,z+height*sin(tau*i/sides))
              for y,z,width,height in stations for i in range(sides)]
    n=len(vertices)
    faces=[(k*sides+i,k*sides+(i+1)%sides,(k+1)*sides+(i+1)%sides,(k+1)*sides+i)
           for k in range(len(stations)-1) for i in range(sides)]
    faces.extend((tuple(reversed(range(sides))),tuple(range(n-sides,n))))
    return mesh(name,vertices,faces,surface,smooth=True)


def felt_canopy(name, rings, hem_z, y, team):
    # Cut the existing straight roof slope at the top seam of the dyed felt.
    outer,z0=rings[1]
    inner,z1=rings[2]
    radius=outer+(inner-outer)*(hem_z-z0)/(z1-z0)
    hood=profile_z(name,[*rings[:2],(radius,hem_z),*rings[2:]],FELT,
                   center=(0,y),sides=20,cap=True)
    hood.data.materials.append(team)
    for face in hood.data.polygons:
        if face.center.z < hem_z:
            face.material_index=1
    return hood


def fire_ship():
    team=team_cloth()
    deck=.203
    raft(1.91,.75,.119,deck,oiled_hide())
    # A broad-shouldered, upturned copper beak is the only high shape at the
    # front. The scalloped crest and black end can be seen against open water.
    prow=[(-.13,.348,.17,.101),(-.29,.367,.147,.131),(-.47,.429,.116,.147),
          (-.61,.53,.094,.14),(-.72,.685,.083,.140),(-.83,.759,.103,.106),
          (-.92,.769,.129,.106),(-1.005,.745,.130,.096)]
    body=cast_silhouette("Cast bird-beak silhouette of the fire boat",prow,"metal_copper",12)
    lip=cast_silhouette("Soot-black sealed beak end",[(-.977,.754,.133,.099),
             (-1.012,.746,.140,.105),(-1.026,.741,.118,.085)],"metal_iron",12)
    cheek=[]
    for side in (-1,1):
        ridge=[(side*.066,-.52,.51),(side*.058,-.53,.651),(side*.064,-.64,.607),
               (side*.058,-.648,.758),(side*.055,-.746,.773),(side*.071,-.73,.678)]
        cheek.append(mesh("Flared cheek of the prow effigy",ridge+[(x+side*.014,y,z) for x,y,z in ridge],
            [tuple(range(6)),tuple(reversed(range(6,12)))]+[(i,(i+1)%6,6+(i+1)%6,6+i) for i in range(6)],
            "metal_copper"))
    for side in (-1,1):
        beam("Carved dark prow cheek",(side*.195,-.18,deck+.028),(side*.09,-.66,.475),
             .082,.094,TIMBER,bevel=.006)
    box("Low felt-lined seat behind the effigy",(0,-.236,.277),(.44,.36,.095),TIMBER,bevel=.008)
    # A low copper-capped crew hood echoes a ger rather than a sailing rig.
    x,y=0,.51
    profile_z("Dark circular wheelhouse sill",[(.202,deck+.02),(.232,deck+.07),
              (.221,.414)],TIMBER,center=(x,y),sides=16,cap=True)
    hood=felt_canopy("Shallow aft ger hood",[(.255,.402),(.268,.437),(.182,.511),(.067,.555)],
                     .460,y,team)
    binding=profile_z("Dyed skirt of wheelhouse hood",[(.257,.406),(.268,.442)],
                      team,center=(x,y),sides=20)
    groups=paddles(1.91,.75,deck,(-.17,.085))
    groups.extend((("Nozzle",(0,-.25,.331),[body,lip,*cheek]),("Sail",(0,y,.425),[hood,binding]),
                   marked_flag(-.13,.64,deck,.666,.22,.203,team,broad=True)))
    return groups


def demolition_raft():
    team=team_cloth()
    deck=.159
    raft(1.20,.635,.095,deck,oiled_hide())
    clay=plain("Burnished red-brown river pottery",(.39,.144,.067),.80)
    earthenware=plain("Pale ochre slip on small jar",(.54,.337,.165),.86)
    x,y=.006,-.13
    foot=deck+.028
    # A nearly level shoulder breaks sharply into a long neck, with a flat,
    # broad rolled lip. These separate bands survive the 24 px side view.
    sections=[(.106,foot),(.145,.215),(.201,.263),(.248,.347),(.255,.447),
              (.250,.526),(.235,.575),(.207,.604),(.118,.619),(.062,.632),
              (.052,.651),(.052,.780),(.135,.784),(.163,.799),(.164,.870),
              (.154,.890),(.120,.894)]
    cargo=[profile_z("Large belly and rolled lip of the sealed pottery jar",sections,clay,
                     center=(x,y),sides=24,cap=True)]
    cargo.append(profile_z("Dark inset pottery stopper",[(.121,.878),(.121,.896),(.109,.906)],
                 TIMBER,center=(x,y),sides=12,cap=True))
    cargo.append(profile_z("Broad clan-coloured fabric girdle",[(.254,.395),(.258,.427),
                 (.258,.458)],team,center=(x,y),sides=24))
    for side in (-1,1):
        handle=[(x+side*r,y-.012,z) for r,z in ((.191,.603),(.232,.616),(.261,.60),
                (.271,.566),(.258,.538),(.245,.532))]
        cargo.append(tube("Loop formed in the jar shoulder",handle,.015,clay,sides=7))
    for xx,yy in ((-.18,.321),(.17,.35)):
        cargo.append(profile_z("Small sealed jar by the central amphora",[(.052,foot),(.077,.229),
                   (.084,.280),(.067,.309),(.039,.326),(.050,.357)],earthenware,
                   center=(xx,yy),sides=14,cap=True))
    for side in (-1,1):
        box("Low larch crib beside the cargo",(side*.159,y,.234),
            (.056,.399,.078),TIMBER,bevel=.006)
    cord=plain("Ochre wool twist of the jar tassels",(.71,.43,.143),.89)
    knot=(.144,.420,.195)
    # The long braid hugs the glaze around the lip, neck and belly, leaving
    # open sky on both sides of the pottery neck in side view.
    braid=[(x+dx,y+dy,z) for dx,dy,z in ((.051,-.098,.893),(.073,-.133,.885),
           (.082,-.144,.859),(.081,-.142,.802),(.067,-.118,.784),(.023,-.049,.776),
           (.026,-.048,.704),(.026,-.051,.638),(.064,-.102,.616),(.147,-.145,.601),
           (.229,-.083,.553),(.254,.053,.451),(.183,.168,.348),(.152,.171,.299))]
    cargo.append(tube("Long gold braid on the jar and cargo crib",braid+[(.160,.089,.251),
                      (.155,.122,.197),(.117,.204,.174),(.096,.286,.174),(.101,.366,.2),knot],
                      .011,cord,sides=6))
    for xx,yy in ((-.18,.321),(.17,.35)):
        cargo.append(tube("Little jar tassel gathered at the stern",[(xx+.019,yy,.351),
              (xx+.034,yy+.039,.342),(xx+.046,yy+.045,.312),(xx+.058,yy+.063,.283),
              (xx+.035,yy+.076,.233),(xx,yy+.086,.196),((xx+knot[0])*.5,.422,.190),knot],
              .010,cord,sides=6))
    cargo.append(tube("Upturned end of the gathered cords",[knot,(.162,.417,.197),
                      (.177,.425,.212)],.011,cord,sides=6))
    spark=mesh("Emissive fleck at the stern tassel",[(.167,.416,.200),(.193,.419,.211),
               (.188,.439,.209),(.162,.436,.216),(.166,.423,.233),(.180,.426,.196)],
               [(0,1,4),(1,2,4),(2,3,4),(3,0,4),(1,0,5),(2,1,5),(3,2,5),(0,3,5)],
               ember_material())
    cargo.append(spark)
    groups=paddles(1.20,.635,deck,(.13,))
    groups.extend((("Cargo",(x,-.055,foot),cargo),marked_flag(-.18,.388,deck,.495,.158,.138,team)))
    return groups


def cannon_galleon():
    team=team_cloth()
    deck=.271
    raft(2.60,1.08,.159,deck,oiled_hide())
    # A broad, raised forward deck carries one dark, emphatic horizontal
    # casting. This axial silhouette contrasts with the Aegis gunports.
    for s in (-1,1):
        beam("Raked planked side of the forward dais",(s*.318,-.99,deck+.03),
             (s*.337,-.32,.49),.143,.179,TIMBER,bevel=.009)
    box("Heavy larch dais for the great casting",(0,-.52,.474),(.83,.90,.148),TIMBER,bevel=.009)
    for s in (-1,1):
        for j in range(3):
            y=-.75+j*.25
            box("Thick felt-faced side screen",(s*.403,y,.614),(.073,.203,.232),
                FELT,bevel=.010)
        box("Solid oak saddle cheeks",(s*.155,-.507,.593),(.087,.51,.204),PALE_WOOD,bevel=.006)
    iron="metal_iron"
    bore=cast_silhouette("Great opaque barrel of the imperial raft",
            [(-.018,.688,.134,.116),(-.070,.70,.166,.144),(-.27,.708,.151,.137),
             (-.61,.738,.136,.131),(-.975,.791,.133,.131),(-1.14,.813,.156,.153),
             (-1.191,.817,.163,.161)],iron,16)
    pieces=[bore]
    for y,z,r in ((-.18,.705,.151),(-.49,.732,.143),(-1.128,.81,.157)):
        pieces.append(cast_silhouette("Moulded copper band across the imperial casting",
                     [(y+.035,z,r,r*.94),(y+.024,z,r+.010,r*.94+.011),
                      (y-.02,z+.002,r+.010,r*.94+.012),(y-.034,z+.004,r,r*.94)],
                      "metal_copper",16))
    dark=plain("Dark sealed lip of the galley gun",(.036,.030,.026),.8)
    pieces.append(cast_silhouette("Dark muzzle face", [(-1.191,.817,.14,.132),
                  (-1.196,.817,.122,.118)],dark,16))
    # An elevated ger gallery aft echoes the Khanate's shore watchtowers.
    y=.664
    upper=.774
    profile_z("Octagonal larch wardroom",[(.328,deck+.019),(.362,.369),(.314,.649),
              (.326,.719)],TIMBER,center=(0,y),sides=8,cap=True)
    profile_z("Overhanging gallery band",[(.321,.648),(.393,.702),(.405,upper)],
              PALE_WOOD,center=(0,y),sides=8,cap=True)
    for i in range(8):
        a=tau*i/8
        beam("Open timber wheelhouse rail and pillar",(.32*cos(a),y+.32*sin(a),upper-.015),
             (.332*cos(a),y+.332*sin(a),1.002),.051,.050,TIMBER,bevel=0)
    hood=felt_canopy("Shallow felt canopy over the open gallery",[(.414,.989),(.429,1.026),
                     (.329,1.085),(.109,1.205)],1.064,y,team)
    skirt=profile_z("Player-colour edge of the high felt canopy",[(.413,.983),(.429,1.017)],
                    team,center=(0,y),sides=20)
    groups=paddles(2.60,1.08,deck,(-.26,-.06,.14))
    groups.extend((("BowRig",(0,-.354,.61),pieces),("Sail",(0,y,1.016),[hood,skirt]),
                   marked_flag(-.282,.82,deck,1.316,.248,.256,team,broad=True)))
    return groups


def build(key):
    return {"fire_ship":fire_ship, "demolition_raft":demolition_raft,
            "cannon_galleon":cannon_galleon}[key]()
