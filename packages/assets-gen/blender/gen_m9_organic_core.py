"""M9 opening cast. Figure coordinates are in standing heights, with -Y forward."""

from math import cos, pi, radians, sin, sqrt, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Quaternion, Vector

from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from hero_figures import BASE_PROFILE, COLORS, drape, pigments
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh
from unit_motion import animate_unit


OPEN = (False, False)
PEOPLE = ('villager', 'archer', 'monk')
BODY_SCALE = .74  # One Blender metre is one tile. Keep the opening cast in scale.
GRIPS = {
    'villager': {'L': (.192, -.034, .450), 'R': (-.190, -.095, .485)},
    'archer': {'L': (.204, -.115, .475), 'R': (-.186, -.040, .460)},
    'monk': {'L': (.114, -.133, .570), 'R': (-.187, -.104, .620)},
}
BODY_PIGMENTS = {
    'complexion': ('d9a27e', 'skin'), 'warm_skin': ('cb9270', 'skin'),
    'beard_brown': ('63452e', 'hair'), 'temple_grey': ('b8aea0', 'hair'),
    'beard_grey': ('c9bfb0', 'hair'), 'moleskin': ('64503f', 'cloth'),
    'boot': ('75492e', 'leather'), 'sole': ('47342b', 'leather'),
    'linen_sleeve': ('f2dfb9', 'cloth'),
}


def portrait(mesh, kind):
    head = mesh.brush('Head')
    older = kind == 'monk'
    # Horizontal skull contours distinguish a recessed orbit, high cheek, jaw
    # hinge and projecting chin. The back of the skull stays round in profile.
    skull = []
    for z, width, noseward, rear, orbit in (
        (.834,.028,-.051,.016,0), (.844,.045,-.066,.028,0),
        (.861,.059,-.065,.045,0), (.883,.067,-.064,.059,0),
        (.900,.072,-.068,.068,-.003), (.919,.073,-.064,.072,.004),
        (.936,.072,-.071,.073,-.001), (.955,.070,-.065,.070,0),
        (.976,.063,-.052,.061,0), (.990,.048,-.035,.047,0),
        (1,.022,-.012,.027,0),
    ):
        half = [(0,noseward,z), (.42*width,noseward+.001+orbit,z),
                (.76*width,noseward+.009+orbit,z), (.96*width,noseward+.033,z),
                (width,.002,z), (.84*width,rear*.68,z), (.5*width,rear*.94,z), (0,rear,z)]
        skull.append(half + [(-x,y,z0) for x,y,z0 in half[-2:0:-1]])
    # The hat and hood cover the crown; only the friar needs the scalp rings.
    head.sections(skull if older else skull[:8],'complexion',(False,older))

    # The bridge, small alar wings and tip form a single wedge with a rounded underside.
    nose = [[(-w,back,z),(-.68*w,front+.003,z),(0,front,z),
             (.68*w,front+.003,z),(w,back,z),(0,back+.006,z)]
            for z,w,front,back in ((.884,.008,-.077,-.063),(.890,.016,-.089,-.065),
                                   (.897,.013,-.094,-.066),(.911,.009,-.086,-.065),
                                   (.932,.008,-.072,-.065))]
    head.sections(nose,'warm_skin')
    hair = 'temple_grey' if older else 'beard_brown'
    beard = 'beard_grey' if older else 'beard_brown'
    for s in (-1,1):
        head.loft([(s*.066,.001,.890,.006,.009),(s*.072,.001,.900,.010,.013),
                   (s*.073,0,.915,.010,.014),(s*.068,0,.922,.007,.011)],
                  'warm_skin',6)
        # Narrow almond-shaped eyes sit below brows. Ivory is deliberately
        # warmer and darker than white, so the eyes read at both zoom levels.
        def lid(x,z,depth=0):
            return (s*x,-.071+(x-.019)*.27+depth,z)
        eye = [lid(.016,.917),lid(.024,.921),lid(.035,.922),lid(.047,.918),
               lid(.036,.915),lid(.025,.914)]
        head.solid(eye,[(0,1,2,3,4,5)],'eye')
        head.solid([lid(.024,.920,-.0015),lid(.034,.921,-.0015),lid(.036,.917,-.002),
                    lid(.031,.914,-.002),lid(.025,.915,-.002)],[(0,1,2,3,4)],'iris')
        brow = [lid(.013,.931,-.002),lid(.024,.936,-.002),lid(.041,.935,-.002),
                lid(.054,.928),lid(.040,.930,-.003),lid(.021,.930,-.003)]
        head.solid(brow,[(0,1,5),(1,2,4,5),(2,3,4)],hair)
    if kind == 'villager_female':
        head.solid([(-.021,-.065,.867),(-.007,-.072,.873),(0,-.073,.871),
                    (.007,-.072,.873),(.021,-.065,.867),(0,-.073,.864)],
                   [(0,1,2,5),(2,3,4,5)],'lip')
        for i in mesh.groups['Head']:
            v = mesh.vertices[i]
            v.x *= .90 + .09*min(1., max(0., (v.z-.843)/.060))
        return
    # Beard follows the jaw and stops before the lips. Its arcing upper edge
    # runs from the sideburn to the chin, leaving the cheeks visible.
    def beard_ring(t):
        row = []
        for j in range(15):
            a = -1.80 + j*3.60/14
            side = abs(sin(a))
            ztop = .864 + .053*side**1.65
            zbase = (.830 if older else .828) + .044*side**1.6
            width = (.054,.068,.069)[t]
            radius = (.060,.079,.069)[t]
            z = (zbase, zbase*.62+ztop*.38, ztop)[t]
            row.append((width*sin(a),-.003-radius*cos(a),z))
        return row
    jaw=beard_ring(0)
    underside=[(x*.70,y*.62,z+.004) for x,y,z in jaw]
    drape(head,[underside,jaw,beard_ring(1),beard_ring(2)],beard)
    for s in (-1,1):
        head.plate([(s*.001,-.071,.876),(s*.012,-.073,.880),(s*.029,-.068,.876),
                    (s*.038,-.063,.866),(s*.020,-.071,.871),(s*.004,-.073,.872)],
                   (0,.002,0),beard)
    head.solid([(-.019,-.071,.867),(0,-.073,.869),(.019,-.071,.867),
                (.006,-.072,.865),(-.010,-.072,.866)],[(0,1,2,3,4)],'lip')
    if older:
        # The open forehead and crown are bare; hair only follows the horseshoe.
        rows = []
        for z,r,lower in ((.904,.98,.015),(.927,1.04,.009),(.946,1.03,0),(.957,.98,0)):
            rows.append([(.073*r*sin(a),-.070*r*cos(a)+.002,
                          z-lower*max(0,-cos(a))+.005*sin(a)**2)
                         for a in [1.02+j*(tau-2.04)/18 for j in range(19)]])
        drape(head,rows,hair)
    elif kind == 'villager':
        # Hair at the nape and temples remains visible under the lifted brim.
        rows = [[(.073*f*sin(a),-.071*f*cos(a)+.002,z-.013*max(0,-cos(a)))
                 for a in [1.0+j*(tau-2.0)/15 for j in range(16)]]
                for z,f in ((.908,.98),(.939,1.045),(.963,1.00))]
        drape(head,rows,hair)


def limb_rings(brush, start, end, sections, pigment, sides=8, caps=OPEN):
    """Elliptical sections perpendicular to the limb, with a consistent lateral axis."""
    axis = (end-start).normalized()
    up = axis.cross(Vector((1,0,0))).normalized()
    lateral = up.cross(axis)
    rings = [[start.lerp(end,t) + lateral*(w*cos(tau*j/sides)) + up*(d*sin(tau*j/sides))
              for j in range(sides)] for t,w,d in sections]
    brush.sections(rings,pigment,caps)


def legs(mesh, kind, s, side):
    hip = Vector((s*.067,.007,.508))
    knee = Vector((s*.073,-.013-.007*s,.258))
    x,y = s*.079,.010*s
    mesh.bone('Thigh.'+side,hip,'Root')
    mesh.bone('Shin.'+side,knee,'Thigh.'+side)
    thigh, shin = mesh.brush('Thigh.'+side), mesh.brush('Shin.'+side)
    if kind != 'monk':
        limb_rings(thigh,hip,knee,[(.19,.063,.065),(.52,.056,.058),(.85,.044,.046),
                                   (1.06,.035,.038)],'moleskin')
    # The vamp follows the instep, the back hugs the heel and the inner edge
    # is straighter than the outside. No box or scaled ball for the toe.
    outline = [(0,-.091),(.024,-.086),(.035,-.061),(.030,-.022),(.026,.021),
               (.019,.039),(-.019,.041),(-.027,.025),(-.030,-.035),(-.025,-.075)]
    boot = [[(x+s*dx*f, y+dy*length+shift, z+lift*max(0,-dy/.09))
             for dx,dy in outline] for z,f,length,shift,lift in (
                 (.002,.98,1,0,.004),(.013,1,1,0,.004),
                 (.031,.98,.94,0,.001),(.052,.88,.57,.003,-.004),
                 (.075,.86,.39,.002,0))]
    shin.sections(boot[:2],'sole',(True,False))
    shin.sections(boot[1:],'boot',OPEN)
    if kind != 'monk':
        shin.loft([(x,y,.064,.025,.034),(x,y,.093,.028,.032),
                   (x,y+.006,.145,.039,.043),(x,y,.193,.039,.041)],'boot',8,OPEN)
        shin.loft([(x,y,.181,.041,.044),(x,y,.192,.043,.045),
                   (x,y,.201,.039,.042)],'welt',8,OPEN)
        shin.loft([(x,y,.191,.033,.037),(x,y,.210,.041,.043),
                   (knee.x,knee.y,.241,.037,.040),(knee.x,knee.y,.268,.037,.039)],
                  'moleskin',8,OPEN)
    else:
        shin.loft([(x,y,.066,.027,.033),(x,y,.145,.033,.038)],
                  'moleskin',8,(False,True))


def arms(mesh, kind, s, side):
    shoulder = Vector((s*.138,0,.784))
    elbow = Vector((s*.178,-.012,.609))
    if kind == 'monk':
        elbow = Vector((s*.179,.002,.611 if s<0 else .606))
    grip = Vector(GRIPS[kind][side])
    mesh.bone('Arm.'+side,shoulder,'Chest')
    mesh.bone('Fore.'+side,elbow,'Arm.'+side)
    upper, fore = mesh.brush('Arm.'+side), mesh.brush('Fore.'+side)
    sleeve = {'archer':'kirtle','monk':'habit','villager':'linen_sleeve'}[kind]
    if kind == 'monk':
        limb_rings(upper,shoulder,elbow,[(-.13,.035,.043),(.08,.054,.058),
                    (.42,.059,.064),(1.10,.045,.051)],sleeve,9,(False,False))
        # The thick lower cuff hangs beneath the upturned wrist.
        limb_rings(fore,elbow,grip,[(-.16,.044,.048),(.11,.059,.068),(.47,.065,.080),
                   (.80,.060,.078),(.79,.042,.055)],sleeve,9,(False,False))
    else:
        limb_rings(upper,shoulder,elbow,[(-.13,.032,.041),(.09,.051,.056),
                   (.33,.051,.052),(.66,.043,.048),(.85,.035,.039)],
                   sleeve,8,(True,False))
        limb_rings(upper,shoulder,elbow,[(.75,.039,.043),(.80,.044,.047),(.95,.042,.045),
                   (1.01,.035,.038)],'oat' if kind=='villager' else 'ochre',8)
    skin = [(-.06,.030,.032),(.24,.037,.039),(.51,.031,.033),(.79,.019,.023),(.91,.020,.021)]
    limb_rings(fore,elbow,grip,skin[-3:] if kind=='monk' else skin,'complexion',8)
    if kind == 'archer':
        limb_rings(fore,elbow,grip,[(.32,.037,.039),(.39,.037,.040),(.73,.024,.027),
                   (.77,.024,.026)],'hide',8)
    # A soft palm with a distinct thumb and knuckle ridge stays readable when
    # closed around equipment. The free hand hangs open alongside the apron.
    free = (side == 'L' and kind == 'villager') or (side == 'R' and kind == 'archer')
    x,y,z = grip
    fore.loft([(x+s*.002,y+.002,z-.029,.012,.014),(x+s*.005,y-.002,z-.013,.021,.021),
               (x,y+.002,z+.009,.022,.024),(x-s*.003,y+.005,z+.024,.017,.017)],
              'complexion',8)
    for j in range(3):
        if free:
            base = Vector((x+s*(.013-j*.011),y-.004,z-.014))
            tip = base+Vector((-s*.003,-.006,-.025+.004*abs(j-1)))
        else:
            base = Vector((x+s*.015,y-.005,z+.008-.010*j))
            tip = base+Vector((-s*.014,-.017,-.004))
        fore.rod(base,tip,.007,.005,'warm_skin',4,(False,True))
    fore.rod((x-s*.013,y+.003,z+.014),(x-s*.022,y-.014,z-.003),
             .011,.007,'complexion',6,(False,True))


# M9 COSTUMES

COSTUME_PIGMENTS = {
    'kirtle': ('776b38', 'cloth'), 'habit': ('decda9', 'cloth'),
    'fold': ('b49b75', 'cloth'), 'apron': ('845239', 'leather'),
    'straw': ('e1af51', 'thatch'), 'basket': ('966431', 'wood'),
    'reed': ('cc9956', 'rope'), 'cord': ('ad8953', 'rope'),
    'vellum': ('e1cba4', 'cloth'), 'binding': ('803e33', 'leather'),
}
ARCHER_STRING_REST = (.204, -.041, .475)


def garment_bands(b, rings, tags, cap=False):
    """A single smooth surface, including changes of dye along its courses."""
    start = len(b.mesh.faces)
    count = len(rings[0])
    b.sections(rings, tags[0], (False, cap))
    for j, tag in enumerate(tags):
        b.mesh.face_materials[start+j*count:start+(j+1)*count] = [tag]*count
    if cap:
        b.mesh.face_materials[-1] = tags[-1]


def cloth_rings(levels, count, folds=6):
    # Each course controls the amplitude of the same continuous pleats.
    return [[((w+flute*cos(folds*a+.45))*cos(a),
              (d+flute*cos(folds*a+.45))*sin(a),
              z+wave*(.6*sin(3*a)+.4*cos(5*a+.4)))
             for a in (tau*i/count for i in range(count))]
            for z,w,d,flute,wave in levels]


def apron_panel(b, rows, tag):
    # Wrap the front panel around the three-dimensional girth of the body.
    drape(b, [[(w*t, -d+.036*t*t+.003*sin(5*t+z*3), z+rise*t*t)
               for t in (-1,-.50,0,.50,1)] for z,w,d,rise in rows], tag)


def shoulder_strap(b, path, width, tag):
    drape(b, [[(x+edge*width, y, z) for edge in (-1,1)] for x,y,z in path], tag)


def belt_pouch(b, sign, x, y, z):
    x *= sign
    b.loft([(x,y,z,.020,.015),(x,y-.003,z+.009,.034,.024),
            (x,y,z+.051,.034,.023),(x,y,z+.063,.027,.019)], 'hide', 6)
    drape(b, [[(x+t*w,y-d+.007*t*t,level+.008*t*t) for t in (-1,0,1)]
              for level,w,d in ((z+.064,.029,.016),(z+.054,.036,.026),
                                (z+.033,.028,.028))], 'welt')
    b.jewel((x,y-.030,z+.043),(.004,.003,.004),'gilt')


def straw_hat(b):
    # Model the underside, turned brim, crown and indigo ribbon in one profile.
    rings = []
    for radius,depth,z,warp in (
            (.065,.064,.953,.002),(.134,.125,.949,.017),
            (.132,.124,.954,.017),(.074,.074,.969,.001),
            (.072,.070,.991,.001),(.065,.065,1.016,.002),(.055,.056,1.023,.002)):
        rings.append([(radius*cos(a),.006+depth*sin(a),
                       z+warp*(.78*cos(2*a-.26)-.22*sin(a)))
                      for a in (i*tau/20 for i in range(20))])
    garment_bands(b,rings,['basket','reed','straw','team','straw','straw'],True)


def basket(b):
    # The mouth is genuinely open; the course above the rim turns back into
    # the dark inner wall. Stagger the weave by half a split reed on each row.
    n = 16
    rings = []
    for row,(z,w,d) in enumerate(((.555,.078,.044),(.598,.091,.057),
                                  (.637,.096,.061),(.648,.096,.060),
                                  (.695,.103,.064),(.732,.109,.068),
                                  (.743,.108,.067),(.781,.111,.070),
                                  (.786,.115,.073),(.797,.113,.072),
                                  (.797,.105,.062),(.662,.084,.048))):
        ring = []
        for i in range(n):
            a = tau*i/n
            weft = .0035*cos(pi*(i+row)) if 1<=row<=7 else 0
            cy = .125+.105*(z-.555)
            ring.append(((w+weft)*cos(a),cy+(d+weft)*sin(a),
                         z+(.003 if 1<=row<=7 else .002)*sin(2*a+.55)))
        rings.append(ring)
    start=len(b.mesh.faces)
    garment_bands(b,rings,['basket','basket','reed','basket','basket','reed','basket',
                           'reed','reed','straw','basket'],True)
    for row in (0,1,3,4,6):
        for i in range(n):
            if (i//2+row)%2==0:
                b.mesh.face_materials[start+row*n+i]='reed'


def woodsman(mesh):
    chest, hat = mesh.brush('Chest'), mesh.brush('Head')
    bodice = cloth_rings([(.505,.125,.089,.003,.003),(.586,.097,.073,0,0),
                          (.695,.133,.095,0,0),(.767,.151,.093,0,0),
                          (.807,.066,.055,0,0)], 10)
    garment_bands(chest,bodice,['moss']*4,True)
    skirt = cloth_rings([(.390,.140,.098,.005,.006),(.437,.132,.097,.005,.005),
                         (.535,.117,.087,.002,0)], 10)
    garment_bands(chest,skirt,['quill','quill'])
    apron_panel(chest,[(.322,.124,.122,.013),(.387,.122,.118,.008),
                       (.478,.118,.109,.006),(.552,.104,.094,0),
                       (.600,.087,.092,-.006),(.697,.078,.116,.003),
                       (.741,.073,.112,.003)],'apron')
    apron_panel(chest,[(.374,.062,.125,.006),(.387,.072,.125,.004),
                       (.450,.070,.122,.003),(.462,.071,.121,.002)],'hide')
    for s in (-1,1):
        shoulder_strap(chest,[(s*.064,-.098,.722),(s*.079,-.089,.764),
                               (s*.095,-.046,.796),(s*.095,.011,.805),
                               (s*.091,.076,.780),(s*.070,.106,.719)],.009,'ochre')
        belt_pouch(chest,s,.104,-.055,.456)
    sash=cloth_rings([(.531,.123,.103,.001,.004),(.543,.124,.105,.002,.004),
                      (.564,.122,.106,.001,.003),(.582,.116,.101,.001,.002)],14)
    sash=[[(x,y-.014*max(0,-sin(i*tau/14))**.5,z+.022*x)
           for i,(x,y,z) in enumerate(row)] for row in sash]
    garment_bands(chest,sash,['welt','team','team'])
    scarf=[]
    for z,w,d,sag in ((.772,.074,.065,.053),(.790,.083,.069,.033),
                       (.810,.066,.059,.011),(.817,.054,.049,.005)):
        apron_clearance=(.053 if z<.780 else .031 if z<.800 else .010)
        scarf.append([(w*cos(a),d*sin(a)-apron_clearance*max(0,-sin(a))**2,
                       z-sag*max(0,-sin(a))**2)
                      for a in (tau*i/14 for i in range(14))])
    garment_bands(chest,scarf,['team']*3)
    for s in (-1,1):
        drape(chest,[[(s*.003,-.112,.746),(s*.024,-.113,.746)],
                     [(s*.008,-.120,.719),(s*.032,-.121,.716)],
                     [(s*.020,-.121,.675-.007*s),(s*.039,-.117,.700)]],'team')
    chest.loft([(0,-.116,.729,.008,.006),(0,-.119,.741,.019,.011),
                (0,-.117,.751,.011,.008)],'team',6,(False,True))
    straw_hat(hat)
    basket(chest)
    woodsman_tool(mesh)


def woodsman_tool(mesh):
    mesh.bone('WorkTool',GRIPS['villager']['R'],'Fore.R')
    axe=mesh.brush('WorkTool')
    # The edge sweeps out below the socket, forming the characteristic beard.
    axe.loft([(-.190,-.049,.366,.012,.012),(-.190,-.069,.420,.014,.013),
              (-.190,-.104,.509,.010,.013),(-.190,-.150,.617,.012,.015),
              (-.190,-.174,.680,.015,.014)],'bark',7)
    side=[(-.145,.642),(-.153,.681),(-.182,.694),(-.204,.680),(-.243,.686),
          (-.264,.695),(-.271,.675),(-.271,.650),(-.261,.628),(-.247,.614),
          (-.225,.637),(-.200,.645),(-.174,.634)]
    axe.plate([(-.190,y,z) for y,z in side],(.026,0,0),'steelblue')
    for s in (-1,1):
        x=-.190+s*.0135
        drape(axe,[[(x,y,z),(x,y+.010,z+.002)] for y,z in side[5:10]],'silver')

def ranger_hood(b):
    # A tilted face opening gives the brow a hood peak but leaves the nose and
    # beard in clear silhouette. Successive hoops run from face rim to nape.
    rings = []
    for w,h,cz,cy,lean in ((.068,.087,.913,-.054,-.043),
                            (.079,.094,.912,-.050,-.039),
                            (.084,.103,.915,-.024,-.025),
                            (.087,.106,.916,.014,-.010),
                            (.081,.097,.917,.047,.002),
                            (.061,.073,.918,.078,.006),
                            (.029,.038,.913,.098,.005),
                            (.007,.009,.902,.104,0)):
        ring=[]
        for i in range(16):
            a=i*tau/16
            top=sin(a)
            ring.append((w*cos(a)*(1+.06*max(0,-top)),
                         cy+lean*top-.011*max(0,top)**5,cz+h*top))
        rings.append(ring)
    garment_bands(b,rings,['team']*7,True)


def short_cape(b):
    rings = []
    for z,w,d,ripple,hang in ((.653,.228,.130,.010,.031),
                               (.671,.224,.130,.009,.026),
                               (.725,.215,.124,.007,.022),
                               (.767,.202,.115,.004,.020),
                               (.797,.179,.105,.003,.016),
                               (.808,.116,.082,.002,.016),
                               (.827,.064,.060,.002,.019)):
        ring=[]
        for i in range(22):
            a=tau*i/22
            fold=ripple*(cos(7*a+.65)+.25*sin(3*a))
            ring.append(((w+fold)*cos(a),.006+(d+fold)*sin(a),
                         z+.029*cos(a)**2-hang*max(0,sin(a))+.006*cos(3*a-.5)))
        rings.append(ring)
    garment_bands(b,rings,['team']*6)


def longbow(mesh):
    mesh.bone('BowGrip',(.204,-.115,.475),'Fore.L')
    b=mesh.brush('BowGrip')
    # One oval-section stave sweeps continuously from nock to nock, with a
    # different taper on each limb. The grip and string have their own bind.
    profile=[(.107,-.041,.003),(.132,-.039,.005),(.209,-.052,.007),
             (.290,-.076,.010),(.402,-.112,.011),(.447,-.117,.012),
             (.498,-.117,.012),(.552,-.111,.011),(.668,-.077,.009),
             (.757,-.048,.006),(.814,-.039,.004),(.842,-.041,.003)]
    rings=[[(.204+r*cos(a),y+r*.85*sin(a),z) for a in (tau*i/6 for i in range(6))]
           for z,y,r in profile]
    garment_bands(b,rings,['bark']*5+['welt']+['bark']*5,True)
    for name,z in (('LowerString',profile[0][0]),('UpperString',profile[-1][0])):
        rest=(.204,-.041,z)
        mesh.bone(name,rest,'BowGrip')
        mesh.brush(name).rod(rest,ARCHER_STRING_REST,.0021,.0021,'quill',4,(False,False))


def bowman(mesh):
    b=mesh.brush('Chest')
    doublet=cloth_rings([(.394,.146,.104,.006,.008),(.413,.144,.101,.006,.006),
                        (.469,.130,.094,.004,.004),(.552,.110,.083,.003,0),
                        (.575,.097,.075,0,0),(.625,.120,.093,.003,.006),
                        (.701,.137,.094,.003,.002),
                        (.798,.073,.051,0,0)],18)
    garment_bands(b,doublet,['ochre']+['kirtle']*6,True)
    # The crossing rein lies on top of the shoulder cape and dips below its hem.
    short_cape(b)
    shoulder_strap(b,[(-.100,-.087,.794),(-.086,-.107,.761),(-.051,-.125,.725),
                       (.000,-.132,.680),(.033,-.131,.644),(.052,-.097,.625),(.084,-.071,.584)],
                  .011,'hide')
    belt=cloth_rings([(.554,.113,.086,.002,.002),(.579,.106,.081,0,.002)],16)
    garment_bands(b,belt,['welt'])
    shoulder_strap(b,[(.013,-.089,.572),(.018,-.095,.545),(.031,-.101,.482)],
                  .008,'hide')
    p,q=Vector((.064,.112,.517)),Vector((-.122,.115,.800))
    b.rod(p,q,.035,.044,'hide',9)
    for t,r,tag in ((.12,.038,'team'),(.66,.044,'team'),(.93,.047,'team'),(1,.046,'welt')):
        b.rod(p.lerp(q,t-.025),p.lerp(q,t+.022),r,r,tag,9,(False,False))
    for i in range(5):
        a=tau*i/5
        shaft=q+Vector((.024*cos(a),.018*sin(a),.002))
        tip=shaft+Vector((-.056+.017*cos(a),.015*sin(a),.105+.018*cos(a+.7)))
        b.rod(shaft,tip,.0027,.0027,'bark',4)
        for s in (-1,1):
            feather=[tip+Vector(v) for v in ((.015,0,-.035),(s*.009+.010,.002,-.027),
                                              (s*.009,.002,.001),(0,0,-.007))]
            b.solid(feather,[(0,1,2,3)],'quill')
    ranger_hood(mesh.brush('Head'))
    longbow(mesh)


def habit_and_cowl(b):
    # More pleats at the ankles than the chest, pinched tight at the cord.
    rings=cloth_rings([(.054,.175,.136,.009,.009),(.071,.173,.135,.009,.008),
                       (.080,.173,.134,.009,.008),(.220,.156,.122,.007,.004),
                       (.526,.112,.087,.004,.002),(.567,.094,.075,.002,.004),
                       (.590,.110,.080,.005,.004),(.661,.124,.097,.004,.003),
                       (.743,.142,.092,.002,0),(.785,.138,.078,0,0),
                       (.809,.063,.052,0,0)],28,9)
    garment_bands(b,rings,['habit','team']+['habit']*8,True)
    cowl=[]
    for z,w,d,drop in ((.711,.225,.126,.031),(.721,.221,.126,.029),
                       (.767,.207,.115,.036),(.788,.185,.110,.038),
                       (.801,.158,.100,.033),(.811,.120,.086,.033),
                       (.828,.089,.069,.030),(.838,.065,.055,.020)):
        ring=[]
        for i in range(18):
            a=tau*i/18
            fall=drop*sin(a)**2-.032*cos(a)**2+.004*cos(3*a+.3)
            ring.append((w*cos(a),d*sin(a),z-fall))
        cowl.append(ring)
    garment_bands(b,cowl,['fold','habit','habit','habit','fold','habit','habit'])


def friar(mesh):
    b=mesh.brush('Chest')
    habit_and_cowl(b)
    for s in (-1,1):
        # Each stole is draped against chest, belly and skirt, with a mitred
        # gold tip. Keep all lower fabric and gold well clear of the robe.
        st=[]
        for z,x,y,w in ((.253,.075,-.111,.008),(.266,.074,-.112,.025),
                        (.285,.073,-.113,.025),(.410,.063,-.103,.024),
                        (.548,.050,-.088,.021),(.575,.047,-.083,.022),
                        (.642,.055,-.100,.023),(.714,.067,-.101,.023),
                        (.774,.078,-.088,.023)):
            st.append([(s*(x+t*w),y+.014*t-.004*(1-t*t),
                        z+(.008*abs(t) if z==.253 else 0)) for t in (-1,0,1)])
        drape(b,st[:3],'gilt')
        drape(b,st[2:],'team')
        # Open lozenge embroidery follows the angled face of the band.
        for j in range(2):
            x,y,z=s*.071,-.119,.299+.020*j
            def motif(dx,dz):
                return (x+s*dx,y+.014*dx/.025,z+dz)
            for scale in (-1,1):
                drape(b,[[motif(0,-.011),motif(0,-.008)],
                         [motif(scale*.010,0),motif(scale*.0065,0)],
                         [motif(0,.011),motif(0,.008)]],'gilt')
    cord=cloth_rings([(.552,.104,.082,.002,.003),(.558,.106,.085,.002,.003),
                      (.572,.105,.082,.002,.003)],16)
    garment_bands(b,cord,['cord','cord'])
    for s in (-1,1):
        x=.009*s
        points=[(x,-.091,.563),(x-.005,-.095,.537),(x+.007,-.113,.425),
                (x+.005,-.122,.372+s*.014)]
        for p,q in zip(points,points[1:]):
            b.rod(p,q,.004,.004,'cord',5,(False,False))
        x,y,z=points[-1]
        b.loft([(x,y,z-.020,.006,.006),(x,y,z-.009,.008,.008),
                (x,y,z+.003,.004,.004)],'cord',6)
    belt_pouch(b,-1,.111,.013,.482)
    staff=mesh.brush('Fore.R')
    staff.loft([(-.188,-.104,.012,.006,.006),(-.187,-.104,.035,.009,.009),
                (-.190,-.102,.428,.009,.010),(-.187,-.104,.670,.010,.011),
                (-.188,-.103,.885,.009,.010),(-.190,-.102,.944,.012,.012)],
               'bark',7)
    staff.loft([(-.190,-.102,.927,.012,.012),(-.190,-.102,.936,.017,.017),
                (-.190,-.102,.947,.014,.014),(-.190,-.102,.956,.021,.021),
                (-.190,-.102,.966,.017,.017),(-.190,-.102,.972,.008,.008)],
               'glory',9)
    book=mesh.brush('Fore.L')
    # Rotate the book about the grip; separate text block and leather boards.
    def page(u,d,v):
        return (.105+.91*u+.22*v,-.123+.30*u+d,.610-.20*u+.98*v)
    for d,w,h,th,tag in ((0,.043,.061,.015,'vellum'),(-.012,.046,.064,.005,'binding'),
                          (.012,.046,.064,.005,'binding')):
        book.plate([page(u,d,v) for u,v in ((-w,-h),(w,-h),(w,h),(-w,h))],
                   (0,th,0),tag)


def costume(mesh, kind):
    {'villager': woodsman, 'archer': bowman, 'monk': friar}[kind](mesh)

# End of costume sculpting.


def archery(rig):
    """Keep the string on the fingers through the draw; release before lowering."""
    bpy.data.actions.remove(bpy.data.actions['attack'])
    action = bpy.data.actions.new('attack')
    action.use_fake_user = True
    rig.animation_data.action = action
    bones = rig.pose.bones
    origin = bones['Root'].bone.head_local
    grips = {k: origin+BODY_SCALE*Vector(v) for k,v in GRIPS['archer'].items()}
    # Wrist positions in standing heights. The string hand returns to the cheek
    # while the bow arm extends. The opposite elbow opens behind the shoulder.
    poses = [(1,GRIPS['archer']['L'],GRIPS['archer']['R'],0),
             (8,(.105,-.166,.701),(.063,-.107,.701),0),
             (12,(.085,-.224,.814),(.049,-.117,.812),1),
             (16,(.075,-.289,.839),(-.053,-.072,.855),1),
             (18,(.075,-.289,.839),(-.053,-.072,.855),1),
             (20,(.076,-.278,.830),(-.111,-.006,.847),0),
             (25,(.144,-.181,.654),(-.172,-.043,.634),0),
             (30,GRIPS['archer']['L'],GRIPS['archer']['R'],0)]
    bow = bones['BowGrip']
    join = origin+BODY_SCALE*Vector(ARCHER_STRING_REST)
    for frame in range(1,31):
        i = next(j for j in range(len(poses)-1) if frame<=poses[j+1][0])
        first,last = poses[i:i+2]
        u = (frame-first[0])/(last[0]-first[0])
        u = u*u*(3-2*u)
        hand_positions = {}
        for col,side in ((1,'L'),(2,'R')):
            arm,fore = bones['Arm.'+side],bones['Fore.'+side]
            shoulder,elbow = arm.bone.head_local,fore.bone.head_local
            upper,lower = elbow-shoulder,grips[side]-elbow
            target = origin+BODY_SCALE*Vector(first[col]).lerp(Vector(last[col]),u)
            rest_axis = (grips[side]-shoulder).normalized()
            rest_pole = upper-rest_axis*rest_axis.dot(upper)
            aim = (target-shoulder).normalized()
            # Keeping the elbow in its original plane at rest avoids an IK pop.
            lift = max(0.,min(1.,(target.z-grips[side].z)/(.32*BODY_SCALE)))
            outward = Vector((.75 if side=='L' else -1,.4,-.75))
            pole = rest_pole.normalized().lerp(outward,lift)
            pole = (pole-aim*pole.dot(aim)).normalized()
            d = min((target-shoulder).length,upper.length+lower.length-.00001)
            t = (d*d+upper.length_squared-lower.length_squared)/(2*d)
            next_upper = aim*t+pole*sqrt(max(0,upper.length_squared-t*t))
            next_lower = aim*d-next_upper
            q1 = upper.rotation_difference(next_upper)
            q2 = lower.rotation_difference(next_lower)
            for bone,rotation in ((arm,q1),(fore,q1.inverted()@q2)):
                bone.rotation_mode = 'XYZ'
                euler = rotation.to_euler('XYZ',bone.rotation_euler)
                bone.rotation_euler = euler
                bone.keyframe_insert(data_path='rotation_euler',frame=frame,group=bone.name)
            if side=='L':
                bow.rotation_mode = 'QUATERNION'
                bow.rotation_quaternion = q2.inverted()
                bow.keyframe_insert(data_path='rotation_quaternion',frame=frame,group=bow.name)
            hand_positions[side] = shoulder+aim*d
        contact = first[3]+(last[3]-first[3])*u
        displacement = hand_positions['L']-grips['L']
        moving_join = join.lerp(hand_positions['R']-displacement,contact)
        for name in ('UpperString','LowerString'):
            bone = bones[name]
            tip = bone.bone.head_local
            into_bone = bone.bone.matrix_local.to_quaternion().inverted()
            rest,drew = into_bone@(join-tip),into_bone@(moving_join-tip)
            bone.rotation_mode = 'QUATERNION'
            bone.rotation_quaternion = rest.rotation_difference(drew)
            bone.scale = (1,1,drew.length/rest.length)
            for channel in ('rotation_quaternion','scale'):
                bone.keyframe_insert(data_path=channel,frame=frame,group=name)


def animate_person(rig, kind):
    if kind == 'monk':
        from gen_elite_infantry import perform
        perform(rig,kind)
    else:
        # Supply the original walk, idle, gather/build and grounded death takes.
        animate_unit(rig,'villager' if kind=='villager' else 'bowman',False)
        if kind == 'archer':
            archery(rig)
        else:
            rig.animation_data.action = bpy.data.actions['build']
            tool = rig.pose.bones['WorkTool']
            tool.rotation_mode = 'QUATERNION'
            for f,roll in ((1,0),(7,pi),(11,pi),(20,pi),(27,0)):
                tool.rotation_quaternion = Quaternion(Vector((0,-.35,.94)).normalized(),roll)
                tool.keyframe_insert(data_path='rotation_quaternion',frame=f,group='WorkTool')
        rig.animation_data.action = bpy.data.actions['idle']
        chest = rig.pose.bones['Chest']
        for f,t in ((1,0),(13,1),(25,0),(37,.8),(49,0)):
            chest.scale = (1+.010*t,1+.014*t,1+.008*t)
            chest.keyframe_insert(data_path='scale',frame=f,group='Chest')
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.matrix_basis = Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def build_person(kind):
    female = kind == 'villager_female'
    mesh = UnitMesh(kind)
    pigments(mesh)
    dye = mesh.palette['team'].node_tree.nodes['Principled BSDF']
    dye.inputs['Base Color'].default_value = (.040,.079,.177,1) if kind=='archer' else (.041,.112,.284,1)
    dye.inputs['Roughness'].default_value = .83
    dye.inputs['Metallic'].default_value = 0
    palette = BODY_PIGMENTS | COSTUME_PIGMENTS
    if female:
        from villager_kirtle import FABRICS, dress, bind_cloth
        palette.update(FABRICS)
    for tag,(hex_value,_) in palette.items():
        rgb = [int(hex_value[i:i+2],16)/255 for i in (0,2,4)]
        color = [c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in rgb]
        mesh.palette[tag] = make_pbr_material('MAT_M9_'+tag.upper(),(*color,1))
    votive = {}
    if kind == 'monk':
        votive['glory'] = mesh.palette['glory'] = make_pbr_material(
            'MAT_VOTIVE_GOLD',(.85,.49,.10,1),roughness=.35,metallic=.45,
            emission_color=(1,.48,.09,1),emission_strength=.55)
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chest',(0,.005,.503),'Root')
    mesh.bone('Head',(0,0,.813),'Chest')
    neck = mesh.brush('Chest')
    neck.loft([(0,0,.785,.051,.048),(0,.003,.818,.048,.045),
               (0,.005,.851,.041,.043)],'warm_skin',10,OPEN)
    portrait(mesh,kind)
    for s,side in ((-1,'R'),(1,'L')):
        legs(mesh,'monk' if female else kind,s,side)
        arms(mesh,'villager' if female else kind,s,side)
    if female:
        cloth_weights = dress(mesh)
        woodsman_tool(mesh)
    else:
        costume(mesh,kind)
    # Lift the chin into the gameplay camera, keeping clothing attached at the nape.
    neck_pivot = mesh.bones['Head'][0]
    lift = Quaternion((1,0,0),radians(-10 if kind!='monk' else -8))
    for i in mesh.groups['Head']:
        mesh.vertices[i] = neck_pivot+lift@(mesh.vertices[i]-neck_pivot)
    if kind=='archer':
        # The bow is canted outboard at rest so its upper limb clears the sleeve.
        cant = Quaternion((0,1,0),radians(23))
        grip = mesh.bones['BowGrip'][0]
        for name in ('BowGrip','UpperString','LowerString'):
            pivot,parent = mesh.bones[name]
            mesh.bones[name] = (grip+cant@(pivot-grip),parent)
            for i in mesh.groups[name]:
                mesh.vertices[i] = grip+cant@(mesh.vertices[i]-grip)
    mesh.vertices = [v*BODY_SCALE for v in mesh.vertices]
    mesh.bones = {key:(pos*BODY_SCALE,parent) for key,(pos,parent) in mesh.bones.items()}
    rig = mesh.assemble()
    if female:
        bind_cloth(rig.children[0],cloth_weights)
    if kind=='archer':
        bpy.ops.object.mode_set(mode='EDIT')
        for name in ('UpperString','LowerString'):
            rig.data.edit_bones[name].align_roll(cant@Vector((0,0,1)))
        bpy.ops.object.mode_set(mode='OBJECT')
    obj = rig.children[0]
    profiles = BASE_PROFILE | {k:v[1] for k,v in (COLORS|palette).items()} | {'glory':'glory'}
    finish_pbr(obj,[profiles[tag] for tag in mesh.face_materials],emissive_materials=votive)
    # A cool, deeper shadow at the feet grades into warm light on the face.
    data = obj.data
    tint = data.color_attributes['Pigment']
    for loop in data.loops:
        height = min(1,max(0,data.vertices[loop.vertex_index].co.z/BODY_SCALE))
        r,g,b,a = tint.data[loop.index].color
        tint.data[loop.index].color = (min(1,r*(.70+.34*height)),min(1,g*(.76+.27*height)),
                                       min(1,b*(.84+.16*height)),a)
    if female:
        animate_unit(rig,'villager',False)
    else:
        animate_person(rig,kind)


def export_asset(directory, kind):
    reset_scene()
    female = kind == 'villager_female'
    human = kind in PEOPLE or female
    if human:
        build_person(kind)
    else:
        from m9_organic_helpers import build_animal
        build_animal(kind)
    model = next(o for o in bpy.context.scene.objects if o.type=='MESH')
    model.data.calc_loop_triangles()
    triangles = len(model.data.loop_triangles)
    cap = 3600 if female else 3000 if human else 2400
    if triangles > cap:
        raise ValueError(f'{kind}: {triangles} triangles, limit {cap}')
    folder = directory if female else directory/('units' if human else 'nature')
    path = folder/(kind+'.glb')
    export_glb(str(path),rigid_parts=human and not female,export_animation_mode='ACTIONS',
               export_skins=True,export_force_sampling=female or kind=='archer' or not human,
               export_tangents=True,export_vertex_color='ACTIVE')
    if female:
        from reanimate_m9_units import AnimationBuffer, Glb
        from unit_motion_grounding import plant_root_tracks
        model = Glb(path.read_bytes())
        path.write_bytes(plant_root_tracks(model,kind,AnimationBuffer(model)))


if __name__ == '__main__':
    outdir,only = generator_args()
    for asset in selected_assets(PEOPLE+('sheep','deer','villager_female'),only,key=str):
        export_asset(outdir,asset)
