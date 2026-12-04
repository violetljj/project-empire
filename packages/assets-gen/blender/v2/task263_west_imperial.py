"""Aegis upper-age civic works, fortifications and waterfront structures."""

from math import cos, sin, tau

from building_fittings import banner, foundation, team_cloth
from mesh import box, mesh, profile_z, tube
from task263_castle import arch_barrel, crenels, square_walk, stone_courses
from task263_eco import arched_panel, archivolt, prism
from task263_west_civic import BRONZE, IRON, LIME, STYLE, block, entry, house, paired_light, roof_shell, timber
from west_europe import SLATE, STONE, WALL, WOOD


def column(x, y, bottom, top, radius):
    profile_z("Turned stone column and splayed capital", [(radius*1.28, bottom),
              (radius*1.28, bottom+.06), (radius, bottom+.105), (radius*.85, top-.13),
              (radius, top-.104), (radius*1.28, top-.067), (radius*1.28, top)],
              LIME, center=(x, y), sides=8, cap=True)


def stairs(x, y, width, run, bottom, top, steps):
    for i in range(steps):
        depth, height = run/steps, (top-bottom)*(i+1)/steps
        block("Worn stone stair tread", (x, y+depth*(i+.5), bottom+height/2),
              (width, depth+.006, height), LIME)


def lookout(x, y, z, width):
    for dx in (-.39, .39):
        for dy in (-.39, .39):
            block("Open watch canopy upright", (x+width*dx, y+width*dy, z+width*.28),
                  (width*.116, width*.116, width*.56), WOOD)
    bottom, top = z+width*.54, z+width*.96
    verts = [(x+s*width*.57, y+t*width*.57, h) for h in (bottom, bottom+.050)
             for s, t in ((-1,-1), (1,-1), (1,1), (-1,1))]+[(x, y, top)]
    faces = [(0,3,2,1)]+[(i, (i+1)%4, (i+1)%4+4, i+4) for i in range(4)]
    faces.extend((i+4, (i+1)%4+4, 8) for i in range(4))
    mesh("Four-sided slate watch canopy", verts, faces, SLATE)


def arsenal(footprint, review):
    foundation("Stone shoe of the arsenal yard", footprint, .089, "stone_rough")
    front = house(-.37, .299, 1.73, 1.574, 1.394, .408, cover=SLATE)
    for px in (-1.08, -.372, .352):
        block("Fitting shop oak upright", (px, front-.037, .873), (.104, .104, 1.073), WOOD)
    block("Horizontal timber between the storeys", (-.371, front-.045, 1.114), (1.705, .10, .119), WOOD)
    entry(-.66, front-.026, .48, .98)
    paired_light(.037, front-.034, .50, .447, .412)
    for cx, cy, top in ((.576, .757, 2.54), (.991, .453, 2.222)):
        stone_courses("Battered flue of the smithy", cx, cy, [(.438,.448,.078,.048),
                     (.405,.407,.799,.045), (.307,.308,1.00,.031), (.267,.277,top-.142,.026),
                     (.345,.351,top-.113,.03), (.347,.35,top,.032)], STONE)
        block("Soot on the open flue", (cx, cy, top+.002), (.211, .214, .010), IRON)
    for px in (-1.053, -.382, .283):
        timber("Open pentice pillar", (px, -1.081, .097), (px, -1.081, .961), .089)
        timber("Pentice knee brace", (px,-1.081,.723), (px,-.887,.957), .064)
    low = [(-1.174,-1.189,.974), (.398,-1.189,.974), (.398,front-.012,1.254), (-1.174,front-.012,1.254)]
    verts = low+[(x,y,z+.058) for x,y,z in low]
    mesh("Roof over the fitting benches", verts, [(3,2,1,0),(4,5,6,7),
         (0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], "wood_shingles")
    for px in (-.776, -.142):
        block("Iron-bound fitting bench", (px, -.85, .511), (.525, .287, .080), WOOD)
        for dx in (-.194,.194):
            block("Bench trestle", (px+dx,-.85,.301), (.077,.231,.364), WOOD)
        block("Smith's anvil base", (px+.048,-.86,.586), (.196,.140,.074), IRON)
    for cy in (-.68,-.245):
        block("Stack of rough iron billets", (.845,cy,.159), (.669,.232,.137), IRON)
        block("Ready bars set apart for fitting", (.845,cy,.284), (.520,.165,.108), IRON)
    banner(STYLE, review, (.256, front-.129, 1.471), .31, .529)


def bastion_shell(outline):
    # A stone skirt rises into the brick band and the open paved terreplein.
    rings = ((1,.065), (1,.222), (.884,1.14), (.904,1.191), (.904,1.294), (.858,1.316))
    n = len(outline)
    verts = [(x*scale, y*scale, z) for scale,z in rings for x,y in outline]
    faces = [tuple(reversed(range(n))), tuple(range(len(verts)-n,len(verts)))]
    for k in range(len(rings)-1):
        for j in range(n):
            a,b = k*n+j,k*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    mesh("Tapered polygonal bastion terrace", verts, faces, STONE)


def stone_bastion(footprint, review):
    foundation("Artillery bastion rock bed", footprint, .072, "stone_rough")
    outline = ((-1.29,-1.32), (-.62,-1.152), (-.448,-.924), (.448,-.924),
               (.62,-1.152), (1.29,-1.32), (1.372,-.635), (1.068,-.356),
               (1.068,.554), (1.317,.756), (1.258,1.245), (-1.258,1.245),
               (-1.317,.756), (-1.068,.554), (-1.068,-.356), (-1.372,-.635))
    bastion_shell(outline)
    for i, (x,y) in enumerate(outline):
        tx,ty = outline[(i+1)%len(outline)]
        count = max(1,round(((tx-x)**2+(ty-y)**2)**.5/.39))
        crenels("Angular parapet over the two salients", (x*.856,y*.856), (tx*.856,ty*.856),
                 1.307,.108,.375,count)
    for side in (-1,1):
        block("Dark embrasure on the face", (side*.975,-1.159,.838), (.172,.060,.097), WOOD)
    entry(0,-.916,.504,.896,.167)
    block("Paved roof of the guard chamber", (-.48,.55,1.362), (.714,.764,.09), LIME)
    lookout(-.48,.55,1.40,.731)
    banner(STYLE,review,(.494,-1.033,1.419),.315,.591)


def arcade(x_positions, y, floor, spring, radius):
    for px in x_positions:
        column(px, y, floor, spring, .103)
    for left,right in zip(x_positions,x_positions[1:]):
        x = (left+right)/2
        archivolt((x,y),(1,0), spring, radius,.119,.249,LIME,stones=9)
    top = spring+radius+.119
    box("Projecting cornice above the arcade", ((x_positions[0]+x_positions[-1])/2,y,top+.041),
        (x_positions[-1]-x_positions[0]+.25,.351,.122), STONE, bevel=.015)


def landmark_imperial_eco(footprint, review):
    foundation("Exchange of Nations paved court", footprint,.112,"stone_rough")
    x,y = 0,.316
    stone_courses("Exchange podium", x,y, [(2.70,2.37,.105,.14),(2.68,2.35,.376,.14),
                  (2.74,2.40,.424,.146)], STONE)
    stone_courses("Exchange counting floor",x,y,[(2.45,2.077,.425,.24),(2.45,2.077,1.978,.24),
                  (2.59,2.209,2.09,.25),(2.60,2.215,2.177,.25)], WALL)
    for px in (-1.429,1.429):
        front = house(px,.202,.745,2.426,1.223,.317,cover=SLATE)
        entry(px,front,.374,.903)
        roof_shell(px,-.888,1.118,.782,.787,.253,SLATE)
        for sign in (-1,1):
            column(px+sign*.280,-1.13,.128,1.089,.082)
    door_y = y-2.077/2
    entry(0,door_y, .811,1.658, floor=.445)
    arcade([-.939,-.313,.313,.939],-1.042,.302,1.427,.213)
    stairs(0,-1.83,2.079,.626,.112,.400,5)
    for px in (-.683,.683):
        paired_light(px,door_y-.033,.681,.653,.396)
    profile_z("Deep two-storey exchange drum", [(1.09,2.137),(1.182,2.202),(1.193,2.355),
              (1.064,2.429),(1.064,3.249),(1.19,3.296),(1.235,3.424),(1.203,3.493)],
              STONE,center=(x,y),sides=12,cap=True)
    for i in range(12):
        a = tau*(i+.5)/12
        dx,dy = cos(a),sin(a)
        origin = (x+1.038*dx,y+1.038*dy)
        arched_panel("Amber light of the trading rotunda",origin,(-dy,dx),2.493,2.972,.118,WOOD)
        archivolt(origin,(-dy,dx),2.972,.122,.055,.100,LIME,stones=7)
    dome = [(1.255,3.446),(1.256,3.521),(1.182,3.595),(1.10,3.84),(.91,4.137),
            (.633,4.416),(.313,4.625),(.206,4.672)]
    profile_z("Hammered copper exchange dome",dome,BRONZE,center=(x,y),sides=32,cap=True)
    for i in range(12):
        a = tau*i/12
        path = [(x+(r+.014)*cos(a),y+(r+.014)*sin(a),z+.012) for r,z in dome[2:]]
        tube("Raised seams from the lantern to the eaves",path,.024,LIME,sides=5)
    profile_z("Bronze finial of the merchants' crown",[(.212,4.659),(.226,4.713),(.105,4.77),
              (.102,4.913),(.175,4.941),(.131,5.007),(.057,5.051),(.033,5.289),(.008,5.342)],
              BRONZE,center=(x,y),sides=12,cap=True)
    for px in (-.940,.940):
        banner(STYLE,review,(px,-1.256,1.765),.389,.771)


def command_pennon(x, y, top, length):
    timber("Iron-capped staff",(x,y,top-.92),(x,y,top+.024),.068)
    uv = ((0,0),(.22,.06),(.45,-.04),(.68,-.07),(.84,-.01),(1,.07))
    verts = [(x+u*length,y+.073*sin(tau*u*1.18),top+float(w)-t*(.331-.13*u))
             for t in (0,1) for u,w in uv]
    verts.append((x+.875*length,y+.073*sin(tau*.875*1.18),top-.103))
    mesh("Split flying command pennon",verts,
         [(i,i+1,i+7,i+6) for i in range(4)]+[(4,5,12),(4,12,10),(10,12,11)],team_cloth())


def landmark_imperial_mil(footprint, review):
    foundation("Flagged command parade terrace",footprint,.106,"stone_rough")
    stone_courses("Tapered lower arsenal terrace",0,.225,[(3.52,2.79,.099,.31),(3.52,2.79,.278,.31),
                  (3.20,2.56,.965,.279),(3.29,2.59,1.018,.27),(3.29,2.59,1.117,.27)],STONE)
    face_y = house(0,.334,2.284,1.85,2.591,.712,wall="plaster_clay",bottom=1.105)
    entry(0,face_y,.779,2.259,floor=1.129)
    for s in (-1,1):
        px = s*.827
        block("Full-height stone quoins on command hall", (s*1.096,face_y,1.968),(.174,.188,1.20),LIME)
        paired_light(px,face_y-.028,1.657,.601,.451)
        for py in (-.251,.316,.910):
            paired_light(s*1.157,py,1.637,.626,.318,side=True)
        tx,ty = s*1.308,-.498
        stone_courses("Faceted command wing turrets",tx,ty,[(.679,.733,.934,.109),(.682,.736,1.198,.109),
                      (.483,.549,1.344,.100),(.483,.549,2.45,.100),(.584,.654,2.51,.1),
                      (.584,.654,2.60,.1)],STONE)
        lookout(tx,ty,2.60,.635)
        banner(STYLE,review,(tx,ty-.364,2.447),.306,.661)
    # The signal tower is a rectangular command block, with an open flag roof.
    tx,ty = 0,.465
    stone_courses("Raised red-and-stone command tower",tx,ty,[(1.064,1.018,2.301,.108),
                  (1.067,1.03,3.023,.108),(1.002,.981,3.144,.090),(1.002,.981,4.356,.090)],
                  "plaster_clay")
    for dx in (-.441,.441):
        for dy in (-.431,.431):
            block("Pale limestone corner pilaster",(tx+dx,ty+dy,3.778),(.137,.145,1.222),LIME)
    for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
        at = (tx+dx*.505,ty+dy*.494)
        arched_panel("Deep lookout window", at, (-dy,dx), 3.606,4.023,.119,WOOD)
        archivolt(at,(-dy,dx),4.023,.122,.062,.111,LIME,stones=7)
    box("Square signal tower cornice",(tx,ty,4.381),(1.183,1.168,.202),LIME,bevel=.016)
    square_walk(tx,ty,1.098,1.079,4.476,.294,3)
    command_pennon(-.092,.411,5.422,1.09)
    for s in (-1,1):
        tx,ty = s*1.484,-1.315
        stone_courses("Paired lowered parade bastions",tx,ty,[(.798,.843,.105,.141),(.772,.824,.351,.132),
                      (.593,.692,.995,.103),(.649,.746,1.072,.105),(.646,.741,1.151,.101)],STONE)
        square_walk(tx,ty,.492,.577,1.144,.269,2)
    stairs(0,-1.876,1.568,.985,.109,1.128,8)
    for s in (-1,1):
        block("Muster balcony parapet",(s*.923,-.979,1.33),(.435,.157,.477),STONE)
        banner(STYLE,review,(s*.851,-1.085,1.526),.364,.714)


def dock(footprint, review):
    # The quay fills the shoreward third. The two piers occupy the actual grid
    # edges and leave open water between and beneath the berths.
    width,depth = footprint
    block("Worked stone at the head of the quay",(0,depth*.332,.102),
          (width,depth*.336,.204),"stone_rough")
    for x in (-1.062,.974):
        w = .55 if x < 0 else .707
        for side in (-1,1):
            px = x+side*w*.35
            block("Continuous oak bearer underneath the berth",(px,-.381,.292),(.116,2.221,.120),WOOD)
            for py in (-1.305,-.715,-.116,.486):
                profile_z("Round oak pile in the tide",[(.082,0),(.085,.22),(.073,.504)],
                          "wood_bark",center=(px,py),sides=8,cap=True)
        pitch = 2.20/19
        for i in range(19):
            # Leave gaps between boards, with a flush outer face at the water's edge.
            near = -depth/2+i*pitch+(.003 if i else 0)
            far = -depth/2+(i+1)*pitch-.003
            block("Individual grey deck plank",(x,(near+far)/2,.369),
                  (w+(.029 if i%4 == 0 else 0),far-near,.073),"wood_planed")
    house(-.417,.962,1.172,.690,1.068,.472,cover="wood_shingles",bottom=.193)
    entry(-.427,.610,.46,.951,floor=.301)
    for s in (-1,1):
        block("Carpenter's black eave braces",(-.42+s*.521,.616,.739),(.085,.094,.779), WOOD)
    # An incomplete hull stays open, so its clinker frames read between the piers.
    hull_center = -.021
    for i,w in enumerate((.062,.173,.292,.340,.335,.290,.175,.071)):
        cy = -1.335+i*.217
        pts = [(hull_center-w,cy,.650),(hull_center-w*.92,cy,.476),(hull_center-w*.53,cy,.288),
               (hull_center,cy,.241),(hull_center+w*.53,cy,.288),(hull_center+w*.92,cy,.476),
               (hull_center+w,cy,.650)]
        tube("Steam-bent exposed ship frame",pts,.024,WOOD,sides=5)
    timber("Exposed keel of the half-built shallop",(hull_center,-1.373,.241),
           (hull_center,.225,.241),.069)
    for s in (-1,1):
        tube("Sheer strake on the rib tops",[(hull_center+s*w,-1.335+i*.217,.641) for i,w in
             enumerate((.062,.173,.292,.340,.335,.290,.175,.071))],.027,"wood_planed",sides=5)
    # A timber jib and the cargo basket mark the landward side of the working slip.
    timber("Dock lifting mast",(.910,.034,.396),(.910,.034,1.842),.135)
    timber("Cantilevered wharf jib",(.910,.034,1.612),(.281,-.466,1.924),.093)
    timber("Lower bracket of the jib",(.909,.034,1.164),(.351,-.409,1.853),.077)
    timber("Suspended tackle line",(.317,-.444,1.902),(.317,-.444,1.206),.027)
    for dx in (-.139,.139):
        timber("Cargo basket sling",(.317,-.444,1.227),(.317+dx,-.444,.960),.019)
    profile_z("Woven dock basket",[(.134,.778),(.177,.930),(.181,.960)],"wood_planed",
              center=(.317,-.444),sides=12,cap=True)
    for px,py in ((-.938,-.877),(.963,-.948)):
        profile_z("Iron-banded mooring bollard",[(.102,.405),(.114,.437),(.065,.476),
                  (.060,.569),(.119,.601),(.121,.635)],WOOD,center=(px,py),sides=9,cap=True)
    banner(STYLE,review,(-.725,.464,1.182),.318,.401)


def harbor_fort(footprint, review):
    foundation("Coastal fort rock foundation",footprint,.083,"stone_rough")
    # The sea gate is open between two battered flanking piers. You can see the
    # shaded vault and raised barred gate all the way back from the waterline.
    for s in (-1,1):
        cx,cy = s*.616,-.217
        stone_courses("Sloped stone shoulder of the sea gate",cx,cy,[(.677,1.066,.075,.103),
                      (.679,1.068,.292,.103),(.548,.901,1.208,.096),(.600,.953,1.252,.107),
                      (.600,.953,1.371,.107)],STONE)
        block("Slit under the battery parapet",(cx,-.674,.974),(.144,.045,.116),IRON)
    arch_barrel((0,-.178),(1,0),.358,.61,1.377,.907)
    archivolt((0,-.646),(1,0),.610,.358,.104,.142,LIME,stones=11)
    for s in (-1,1):
        block("Stone jamb below arch spring",(s*.407,-.644,.339),(.106,.142,.550),LIME)
    for dx in (-.289,-.192,-.096,0,.096,.192,.289):
        timber("Raised sea-grille bar",(dx,-.205,.469),(dx,-.205,1.071),.031,IRON)
    for z in (.611,.789):
        block("Sea grille crosspiece",(0,-.202,z),(.738,.049,.041),IRON)
    stone_courses("Arcaded battery platform",0,-.187,[(1.717,1.03,1.33,.13),
                  (1.776,1.066,1.375,.14),(1.776,1.066,1.455,.14)],LIME)
    square_walk(0,-.187,1.60,.951,1.449,.312,4)
    x,y = .139,.475
    profile_z("Six-sided coast watch shaft",[(.513,.075),(.513,.241),(.453,.773),(.408,1.509),
              (.407,1.972),(.471,2.071),(.479,2.154)],STONE,center=(x,y),sides=8,cap=True)
    for dx,dy in ((1,0),(0,-1),(-1,0),(0,1)):
        at = (x+.407*dx,y+.407*dy)
        arched_panel("Shuttered garrison light",at,(-dy,dx),1.627,1.852,.074,WOOD)
    for i in range(8):
        a = tau*i/8
        cx,cy = x+.327*cos(a),y+.327*sin(a)
        block("Sea-watch balcony upright",(cx,cy,2.432),(.085,.085,.559),WOOD)
    profile_z("Stepped slate cap of the watch lantern",[(.502,2.680),(.512,2.735),(.363,2.806),
              (.113,3.063),(.047,3.094)],SLATE,center=(x,y),sides=8,cap=True)
    profile_z("Copper finial",[(.057,3.083),(.067,3.122),(.024,3.174),(.006,3.251)],
              BRONZE,center=(x,y),sides=8,cap=True)
    banner(STYLE,review,(.644,-.774,1.562),.315,.536)
