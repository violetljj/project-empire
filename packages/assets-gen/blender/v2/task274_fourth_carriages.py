"""Imperial supply trains and hand-built wheeled guild equipment."""
from math import cos, pi

import bpy

from building_fittings import team_cloth
from mesh import mesh, plain, profile_z, tube
from task264_galleon import BRONZE, DECK, IRON, OAK, bar, board, display_muzzle, spar
from task271_fleet_forms import ensign


def ram_roof(byz):
    half=.27
    colour=plain("Wine-red scale-clad timber",(.217,.053,.035),.73) if byz else OAK
    for side in (-1,1):
        for y in (-.31,.31):
            bar("Pavilion post",(side*.202,y,.25),(side*.207,y,.51),.037,.039,DECK)
    section=[(half*u,.47+.162*(1-abs(u))**(.65 if byz else 1)) for u in (-1,-.55,0,.55,1)]
    points=[(x,y,z-d) for d in (0,.021) for y in (-.398,.398) for x,z in section]
    faces=[(i,i+1,i+6,i+5) for i in range(4)]
    faces += [(i+15,i+16,i+11,i+10) for i in range(4)]
    faces += [(i,i+10,i+11,i+1) for i in range(4)] + [(i+5,i+6,i+16,i+15) for i in range(4)]
    faces += [(0,5,15,10),(4,14,19,9)]
    mesh("Arched scale canopy" if byz else "Pitched oak canopy",points,faces,colour)
    if byz:
        binding = BRONZE
    else:
        from task280_guild_vehicle_iron import iron, rivet
        binding = iron()
    for y in (-.350,-.145,.092,.333):
        tube("Gilded transverse rib" if byz else "Dark forged keeper",
             [(x,y,z+.009) for x,z in section],.013,binding,sides=5)
        if not byz:
            for x,z in (section[1],section[-2]):
                rivet((x,y,z+.019),(x,y,z+.028),.017)
    for side in (-1,1):
        board("Owner-colour valance",(side*half,0,.449),(.018,.657,.065),team_cloth())


def cheek_plates(key,byz):
    z=.359 if key!="trebuchet" else .418
    if not byz:
        from task280_guild_vehicle_iron import black_prop, carriage, iron, worn
        carriage(key)
        if key == "bombard_cannon":
            for piece in bpy.context.scene.objects:
                if piece.name.startswith(("Retained carriage Mechanism","Painted black powder-cart mouth")):
                    black_prop(piece)
    for side in (-1,1):
        x=side*.221
        if byz:
            spar("Embossed imperial roundel",(x,.111,z),(x+side*.022,.111,z),.088,.090,BRONZE,12)
            spar("Oxblood centre of roundel",(x+side*.023,.111,z),(x+side*.038,.111,z),
                 .071,.039,plain("Cinnabar leather",(.365,.069,.040),.79),10)
        else:
            board("Hammered corner iron",(x,.128,z),(.035,.246,.142),iron())
            for y in (.048,.211):
                spar("Peened iron fastener",(x+side*.017,y,z+.014),(x+side*.025,y,z+.014),
                     .019,.017,worn(),6)
            bar("Brace across the cheeks",(x+side*.014,.026,z-.076),
                (x+side*.014,.222,z+.065),.018,.021,DECK)


def organ_face(groups):
    # Sculptural, sealed barrels in a wide cradle. These pieces only express
    # the recognisable repeating-pipe silhouette and move on the existing rig.
    from task280_guild_vehicle_iron import black_prop
    _,pivot,parts=next(group for group in groups if group[0]=="Mechanism")
    for obj in parts:
        bpy.data.objects.remove(obj,do_unlink=True)
    parts.clear()
    y,z=pivot.y,pivot.z
    parts.append(board("Wide fluted display cradle",(0,y-.040,z),(.506,.284,.077),OAK))
    for i in range(7):
        x=(i-3)*.071
        start=(x,y+.084,z+.051)
        end=(x*1.11,y-.347-.045*cos(pi*(i-3)/6),z+.099)
        parts.append(black_prop(display_muzzle("Sealed organ-pipe silhouette",start,end,.032)))
    for yy in (-.181,.052):
        parts.append(bar("Copper keeper across pipes",(-.249,y+yy,z+.101),(.249,y+yy,z+.101),
                         .021,.020,BRONZE))


def trade_goods(byz):
    if byz:
        clay=plain("Burnished russet trade amphora",(.32,.103,.049),.70)
        for x in (-.17,.12):
            for y in (-.053,.212):
                profile_z("Pointed olive-oil amphora",[(.049,.688),(.105,.75),(.112,.895),
                    (.083,.947),(.038,.980),(.040,1.035),(.057,1.047)],clay,center=(x,y),sides=10,cap=True)
                for side in (-1,1):
                    tube("Looped amphora ear",[(x+side*.047,y,.988),(x+side*.101,y,1.001),
                         (x+side*.131,y,.957),(x+side*.101,y,.911)],.013,clay,sides=5)
        board("Long chest of woven brocade",(0,.555,.822),(.59,.377,.242),plain(
              "Wine-red merchant chest",(.272,.055,.039),.75))
        for x in (-.224,.224):
            board("Gilded chest straps",(x,.555,.950),(.032,.386,.018),BRONZE)
        board("Seat-colour cloth over the lid",(.02,.555,.961),(.223,.382,.022),team_cloth())
    else:
        from task280_guild_vehicle_iron import cart, iron
        cart()
        for side in (-1,1):
            for i in range(3):
                board("Billet beneath merchant frame",(side*.172,-.065+i*.204,.806),
                      (.267,.176,.174),DECK)
                board("Bent iron bundle",(side*.172,-.065+i*.204,.923),
                      (.245,.127,.042),iron())
        for i in range(3):
            spar("Lashed workshop blanks",(-.247,.506+i*.092,.813),(.247,.506+i*.092,.813),
                 .044,.044,iron(),8)
        board("Guild inspection board",(0,.595,.878),(.315,.258,.024),team_cloth())
    ensign(.65,.75,1.20,True,x=-.29,l=.25)
