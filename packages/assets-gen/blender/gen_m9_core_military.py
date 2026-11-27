"""Build the six M9 standing-army miniatures from their four-view concept sheets."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets


def textile_swatch(kind, size):
    """Paint the individual links, quilt stitches or shingled lames at atlas resolution."""
    import numpy as np
    v, u = (np.indices((size, size)) + .5) / size
    tau = 2 * np.pi
    if kind == 'mail':
        def links(x, y, slant):
            x, y = x % 1 - .5, y % 1 - .5
            radius = np.hypot((x + slant * y) * 2.65, y * 2.15)
            return np.exp(-((radius - .73) / .19) ** 2)
        wire = np.maximum(links(u * 7, v * 7, .38), links(u * 7 + .5, v * 7 + .5, -.38))
        h = .45 * wire
        tint, rough, metal = .55 + .44 * wire, .58 - .24 * wire, .54 + .36 * wire
    elif kind == 'quilt':
        a, b = (u + v) * 3, (u - v) * 3
        seams = np.minimum(abs(np.sin(np.pi * a)), abs(np.sin(np.pi * b)))
        cushion = np.tanh(3 * seams)
        thread = np.exp(-(seams / .13) ** 2) * (.5 + .5 * np.cos(tau * 14 * u)) ** 2
        h = .20 * cushion + .12 * thread
        tint = .67 + .28 * cushion + .10 * thread
        rough, metal = .87 - .05 * thread, np.zeros_like(h)
    else:
        row = v * 13
        x, y = (u * 14 + .5 * np.floor(row)) % 1 - .5, row % 1
        edge = np.minimum(.5 - abs(x), np.minimum(y, 1 - y))
        plate = np.clip(edge * 14, 0, 1)
        stud = np.exp(-((abs(x) - .26) ** 2 + (y - .76) ** 2) / .005)
        h = .25 * plate * (1 - .64 * y) + .22 * stud
        tint, rough, metal = .61 + .31 * plate + .08 * stud, .54 - .14 * plate, .27 + .51 * plate
    dy, dx = np.gradient(h)
    normal = np.stack((-dx * 2.8, -dy * 2.8, np.ones_like(h)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    albedo = np.repeat(np.clip(tint, 0, 1)[:, :, None], 3, axis=2)
    orm = np.stack((np.clip(.77 + h * .55, 0, 1), rough, metal), axis=-1)
    return albedo, normal * .5 + .5, orm


def finish_military_pbr(model, profiles):
    """Keep the shared three-map material and fill its reserved garment swatches."""
    from math import ceil, sqrt
    import numpy as np
    from pbr_craft import finish_pbr, GUTTER
    profiles = list(profiles)
    # These unused cells provide UV spans of 10 cm, 20 cm and 65 cm respectively.
    cells = {'mail': 'berry_skin', 'quilt': 'fleece', 'lamellar': 'shingle'}
    if model.name in MOUNTED:
        blend_horse_joints(model)
    mapped = [cells.get(p, p) for p in profiles]
    finish_pbr(model, mapped)
    # The neutral gallery pose wears the cobalt livery in the turnaround paintings.
    team = model.data.materials['MAT_TEAM_COLOR']
    team.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.035, .078, .245, 1)
    active = set(profiles).intersection(cells)
    if not active:
        return
    kinds = sorted(set(mapped) - {'team', 'amber'})
    columns = ceil(sqrt(len(kinds)))
    images = {n.image.name.rsplit(' ', 1)[-1]: n.image for n in model.data.materials[0].node_tree.nodes
              if n.type == 'TEX_IMAGE'}
    width = images['Albedo'].size[0]
    cell = width // columns
    patches = {kind: textile_swatch(kind, cell - 2 * GUTTER) for kind in active}
    for channel, role in enumerate(('Albedo', 'Normal', 'ORM')):
        image = images[role]
        pixels = np.empty((width, width, 4), dtype=np.float32)
        image.pixels.foreach_get(pixels.ravel())
        for kind, swatches in patches.items():
            idx = kinds.index(cells[kind])
            x, y = idx % columns * cell, idx // columns * cell
            pixels[y:y+cell, x:x+cell, :3] = np.pad(swatches[channel],
                                                       ((GUTTER, GUTTER), (GUTTER, GUTTER), (0, 0)),
                                                       mode='edge')
        image.pixels.foreach_set(pixels.ravel())
        image.pack()


def blend_horse_joints(model):
    """Flex the coat across the poll, shoulder, stifle and hock; preserve hard tack."""
    from m9_cavalry_helpers import BREEDS
    coat, _, scale_y, scale_z = BREEDS[model.name]
    data = model.data
    coat_slot = data.materials.find('MAT_HORSE_' + coat.upper())
    vertices = {idx for poly in data.polygons if poly.material_index == coat_slot for idx in poly.vertices}
    groups = model.vertex_groups
    origin = model.parent.data.bones['Root'].head_local
    for idx in vertices:
        vertex = data.vertices[idx]
        z = (vertex.co.z - origin.z) / scale_z
        owner = groups[vertex.groups[0].group]
        if owner.name in ('HorseHead', 'Withers'):
            # Oblique transverse rings rise from sternum to poll. Both ends of each
            # ring get the same continuous influence, even across its joint boundary.
            y = (vertex.co.y - origin.y) / scale_y
            head = (z - 1.85*y - 1.02) / .49
            other, t = ('HorseHead', head) if owner.name == 'Withers' else ('Withers', 1 - head)
        elif owner.name.startswith(('Front.', 'Hind.')):
            upper = owner.name.removesuffix('.lower')
            if upper != owner.name:
                other, t = upper, (z - .235) / .095
            elif z < .33:
                other, t = upper + '.lower', (.33 - z) / .095
            else:
                other, t = 'Withers', (z - .52) / .15
        else:
            continue
        t = min(1., max(0., t))
        if t:
            w = t*t*(3 - 2*t)
            owner.add([idx], 1-w, 'REPLACE')
            groups[other].add([idx], w, 'REPLACE')


# Infantry sculpt and clothing

from math import cos, pi, sin, tau
from mathutils import Vector

from hero_figures import BASE_PROFILE, COLORS, OPEN, braid, drape, face, pigments
from unit_mesh import UnitMesh


GRIPS = {
    'militia': ((-.145,-.045,.315),(.148,-.069,.365)),
    'spearman': ((-.147,-.103,.476),(.144,-.053,.400)),
    'skirmisher': ((-.167,-.042,.515),(.155,-.085,.431)),
}


def foot_legs(mesh, kind):
    running = kind == 'skirmisher'
    for s, side in ((-1, 'R'), (1, 'L')):
        hip = Vector((s*.047,0,.375))
        knee = Vector((s*(.076 if running else .057),-.016-s*.012,.203))
        ankle = Vector((s*(.115 if running else .069),.004-s*(.030 if running else .009),.055))
        mesh.bone('Thigh.'+side, hip, 'Root')
        mesh.bone('Shin.'+side, knee, 'Thigh.'+side)
        thigh, shin = (mesh.brush(joint+'.'+side) for joint in ('Thigh','Shin'))
        breeches = 'madder' if kind == 'militia' else 'earthcloth'
        trousers=[(knee.x,knee.y,.187,.026,.027),(knee.x,knee.y-.003,.207,.032,.031),
                  (knee.x+s*.001,knee.y+.005,.220,.032,.038),
                  (s*.051,knee.y+.011,.279,.037,.042),(hip.x,0,.329,.040,.038),
                  (hip.x,.005,.394,.026,.026)]
        thigh.loft(trousers[1:] if running else trousers,breeches,7,(True,False))
        def shinlevels(levels, color, ends=OPEN):
            rings=[]
            for t, width, depth, arc in levels:
                p=ankle.lerp(knee,t)
                rings.append((p.x,p.y+arc,p.z,width,depth))
            shin.loft(rings,color,7,ends)
        shinlevels([(0,.018,.018,0),(.22,.020,.022,.002),(.49,.028,.030,.006),
                    (.73,.031,.034,.007),(.90,.027,.030,.003),(1,.026,.028,0)],
                   'tan' if running else 'boot')
        if running:
            shinlevels([(.75,.032,.034,.006),(.80,.034,.035,.007),
                        (.86,.030,.032,.004),(1.07,.029,.031,0)],breeches)
        else:
            shinlevels([(.75,.031,.032,.006),(.78,.034,.036,.007),(.87,.034,.034,.004),
                        (.91,.030,.031,.003)],'welt')
        # Set the heel behind the ankle and lead the toes forward with slight turnout.
        footprint=[(-.022,-.047),(-.014,-.064),(.009,-.065),(.024,-.046),
                   (.018,.004),(.015,.033),(-.014,.034),(-.019,.019),(-.016,-.008)]
        rings=[]
        for z,width,length,advance in [(0,.97,.96,0),(.012,1,1,0),
                                       (.030,.93,.83,.002),(.060,.69,.46,.006)]:
            ring=[]
            for dx,dy in footprint:
                ring.append((ankle.x+dx*width-s*dy*.13, ankle.y+dy*length+advance,
                             z+(.006*max(0,(-dy-.025)/.043) if z>=.028 else 0)))
            rings.append(ring)
        shin.sections(rings[:2],'welt',(True,False))
        shin.sections(rings[1:],'tan' if running else 'boot',(False,True))
        if running:
            for t in (.18,):
                shinlevels([(t,.022,.024,.002),(t+.045,.022,.024,.002)],'welt')
            for direction,mid in ((1,-.032),(-1,-.023)):
                rows=[]
                for along,width,z in ((-1,.024,.018),(-.53,.023,.039),
                                      (.45,.023,.040),(1,.024,.019)):
                    x=ankle.x+along*width+s*.004
                    y=ankle.y+mid+direction*along*.011
                    rows.append([(x,y-.004,z),(x,y+.004,z+.002)])
                start=len(mesh.faces)
                drape(shin,rows,'welt')
                for k in range(start,len(mesh.faces)):
                    a,b,c=(mesh.vertices[j] for j in mesh.faces[k][:3])
                    if (b-a).cross(c-a).z<0:
                        mesh.faces[k]=mesh.faces[k][::-1]


def foot_arms(mesh, kind, grips):
    for i,(s,side) in enumerate(((-1,'R'),(1,'L'))):
        shoulder = Vector((s*.100,.002,.601))
        elbow = Vector((s*.131,.052 if kind=='skirmisher' and s<0 else .002,.454))
        if kind=='skirmisher' and s<0:
            elbow.z=.488
        if kind=='spearman' and s<0:
            elbow.y=-.009
        hand=Vector(grips[i])
        mesh.bone('Arm.'+side,shoulder,'Chest')
        mesh.bone('Fore.'+side,elbow,'Arm.'+side)
        arm,fore=(mesh.brush(bone+'.'+side) for bone in ('Arm','Fore'))
        def sleeve(brush,start,end,stops,color):
            axis=(end-start).normalized()
            right=axis.cross(Vector((0,1,0))).normalized()
            front=axis.cross(right)
            rings=[]
            for along,rx,ry in stops:
                p=start.lerp(end,along)
                if brush is arm and along<.17:
                    p.x-=s*.021*(.17-along)/.28
                sides=6 if kind=='skirmisher' else 7
                rings.append([p+right*rx*cos(a*tau/sides)+front*ry*sin(a*tau/sides) for a in range(sides)])
            brush.sections(rings,color,(brush is arm,True))
        mail=kind=='militia'
        stops=[(-.11,.023,.026),(-.055,.031,.033),(.12,.039,.036),
               (.36,.037,.036),(.63,.032,.030),(.82,.031,.028),(.965,.027,.026)]
        if kind=='skirmisher':
            stops=[(-.08,.025,.028),(.16,.036,.034),(.46,.033,.031),(.85,.030,.027),(.965,.027,.026)]
        elif kind=='spearman':
            stops=[(-.11,.022,.023),(-.045,.039,.037),(.06,.043,.042),(.13,.033,.032),
                   (.22,.044,.043),(.30,.034,.032),(.42,.041,.040),(.51,.032,.030),
                   (.70,.033,.030),(.95,.027,.026)]
        sleeve(arm,shoulder,elbow,stops,'ringmail' if mail else 'oat')
        end=.30 if not mail else .13
        sleeve(fore,elbow,hand,[(end,.028,.029),(.43,.027,.027),(.72,.020,.022),
               (.98,.016,.015)],'tan')
        sleeve(fore,elbow,hand,[(-.09,.027,.028),(.02,.029,.030),(end,.029,.028),
               (end+.05,.025,.025)],'ringmail' if mail else 'oat')
        if kind=='skirmisher':
            sleeve(fore,elbow,hand,[(.60,.023,.023),(.64,.024,.025),(.85,.020,.022)],'hide')
        x,y,z=hand
        fore.loft([(x,y+.006,z-.018,.012,.011),(x+s*.002,y,z-.009,.019,.017),
                  (x+s*.001,y,z+.009,.020,.016),(x,y+.007,z+.019,.014,.013)],'tan',6)
        fore.rod((x-s*.014,y+.004,z+.008),(x-s*.016,y-.014,z+.002),.010,.005,'cheek',5)


def foot_head(mesh, kind):
    head=mesh.brush('Head')
    # Sculpture in facial coordinates, then map brow, nose, and jaw together to the six-head body.
    start=len(mesh.faces)
    face(head,False)
    if kind=='skirmisher':
        # The swept hair covers the domed scalp, leaving the brow and temples exposed.
        visible=[i for i in range(start,len(mesh.faces)) if not all(mesh.vertices[v].z>=.649
                 for v in mesh.faces[i])]
        mesh.faces[start:]=[mesh.faces[i] for i in visible]
        mesh.face_materials[start:]=[mesh.face_materials[i] for i in visible]
    for s in (-1,1):
        points=[(s*.004,-.106,.576),(s*.020,-.107,.582),(s*.054,-.093,.568),
                (s*.071,-.073,.571),(s*.063,-.075,.543),(s*.033,-.084,.527),
                (s*.012,-.092,.529),(s*.010,-.104,.540),(s*.034,-.102,.549),
                (s*.046,-.094,.558),(s*.020,-.103,.564)]
        head.plate(points,(0,.004,0),'beard')
    if kind=='militia':
        # The mail hood covers the occiput and descends into a short mantle below the jaw.
        head.loft([(0,.009,.489,.103,.082),(0,.010,.503,.102,.080),
                   (0,.014,.543,.083,.073),(0,.017,.594,.091,.075),
                   (0,.021,.637,.092,.079)],'ringmail',12,OPEN)
    if kind!='skirmisher':
        brim=kind=='spearman'
        shell=[(0,.001,.622,.095,.096),(0,.003,.634,.097,.100),
               (0,.006,.652,.094,.096),(0,.009,.673,.083,.088),
               (0,.009,.695,.061,.068),(0,.008,.709,.031,.040),(0,.007,.715,.008,.013)]
        head.loft(shell,'pewter',12)
        if brim:
            rings=[]
            for w,d,zc in ((.093,.097,.645),(.127,.125,.631),(.150,.143,.616),(.150,.143,.620),
                            (.126,.123,.637),(.092,.095,.650)):
                rings.append([(w*cos(a),.004+d*sin(a),zc+.005*cos(2*a)) for a in [j*tau/12 for j in range(12)]])
            head.sections(rings,'pewter',OPEN)
            braid(head,[(0,-.090,.645),(0,-.079,.676),(0,-.050,.697),(0,.004,.717),
                        (0,.062,.696),(0,.094,.655)],.0045,'silver')
        head.loft([(0,.004,.630,.098,.102),(0,.005,.643,.097,.101)],'iron',12,OPEN)
        for i in range(5):
            a=i*tau/5
            head.jewel((.097*cos(a),.005+.101*sin(a),.636),(.003,.003,.003),'gilt')
    else:
        rows=[]
        for z,w,d,edge in ((.606,.088,.092,1),(.645,.093,.096,.5),(.672,.087,.088,.22),
                           (.694,.068,.068,0),(.702,.042,.042,0),(.701,.012,.015,0)):
            rows.append([(w*cos(a)-.009*(1-edge),.001+d*sin(a),
                          z+.035*max(0,-sin(a))*edge-.027*max(0,sin(a))*edge+
                          .007*cos(7*a+.5)*edge) for a in [j*tau/12 for j in range(12)]])
        head.sections(rows,'beard',(False,True))
        # Overlapping locks rise from the side part and fall out across the brow.
        for i in range(8):
            a=-2.87+i*.46
            x,y=cos(a),sin(a)
            root=Vector((-.016+.029*x,.017+.024*y,.704+.003*sin(3*a)))
            ridge=Vector((.068*cos(a+.22)-.009,.080*sin(a+.22),.685+.009*cos(2*a)))
            end=Vector((.094*cos(a-.17),.104*sin(a-.17),.646+.015*sin(2*a)))
            across=Vector((-y,x,0))
            pts=[root,ridge-across*.021,ridge+Vector((.005*x,.006*y,.011)),ridge+across*.019,end]
            head.solid(pts,[(0,1,2),(0,2,3),(1,4,2),(2,4,3)],'hairshade' if i%3 else 'beard')
    for index in mesh.groups['Head']:
        v=mesh.vertices[index]
        v.x*=.60
        y,z=v.y*.625,(v.z-.593)*.72
        v.y=.001+.994*y+.105*z
        v.z=.698-.105*y+.994*z


def foot_coat(mesh, kind):
    chest=mesh.brush('Chest')
    torso='team' if kind=='militia' else 'gambeson' if kind=='spearman' else 'hide'
    chest_rings=[(0,.001,.408,.077,.054),(0,.001,.427,.074,.052),(0,.005,.463,.078,.054),
                 (0,.007,.519,.093,.064),(0,.003,.564,.107,.064),(0,.003,.592,.109,.059),
                 (0,.003,.606,.101,.052),(0,0,.620,.073,.042),(0,0,.628,.042,.035)]
    # The mantle encloses the skirmisher's shoulders above the third button.
    loft=chest_rings[:6]+[chest_rings[-1]] if kind=='skirmisher' else chest_rings
    if kind=='militia':
        # Colour the actual surcoat faces so the chevron hugs both chest and shoulder blades.
        def hem_ring(level):
            ring=[]
            for j in range(16):
                a=-pi/2+j*tau/16
                z=level(abs(cos(a))) if callable(level) else level
                lo,hi=next((lo,hi) for lo,hi in zip(chest_rings,chest_rings[1:]) if lo[2]<=z<=hi[2])
                u=(z-lo[2])/(hi[2]-lo[2])
                _,cy,_,rx,ry=[p+u*(q-p) for p,q in zip(lo,hi)]
                ring.append((rx*cos(a),cy+ry*sin(a),z))
            return ring
        rows=[hem_ring(z) for z in (.408,.427,.475,lambda t:.566-.068*t,
                                    lambda t:.590-.068*t,.600,.609,.620,.628)]
        chest.sections(rows[:4],torso,OPEN)
        chest.sections(rows[3:5],'quill',OPEN)
        chest.sections(rows[4:],torso,(False,True))
    else:
        chest.loft(loft,torso,10 if kind=='skirmisher' else 12,(False,True))
    chest.loft([(0,.001,.614,.036,.031),(0,-.002,.634,.030,.028),(0,-.001,.666,.027,.029)],'tan',10)
    # The two open front edges leave a walking split. Folds narrow toward the belt.
    rows=[]
    for z,w,d,vent,fold in ((.268 if kind=='militia' else .306,.104,.074,.080,.008),
                             (.275 if kind=='militia' else .313,.104,.074,.074,.007),
                             (.349,.092,.065,.052,.005),
                             (.425,.076,.054,.009,.001)):
        row=[]
        for j in range(15):
            a=-pi/2+vent+(tau-2*vent)*j/14
            wv=fold*cos(a*8+.35)
            hem=(.008*cos(5*a+.3) if z<.325 else 0)
            row.append(((w+wv)*cos(a),.003+(d+wv)*sin(a),z+hem))
        rows.append(row)
    drape(chest,rows[:2],'oat' if kind=='militia' else 'ochre' if kind=='spearman' else 'welt')
    drape(chest,rows[1:],torso)
    if kind=='militia':
        for j in (0,-1):
            braid(chest,[row[j] for row in rows],.0023,'oat')
        chest.loft([(0,0,.609,.076,.046),(0,-.001,.622,.057,.039),
                    (0,-.002,.629,.043,.036)],'oat',12,OPEN)
    elif kind=='spearman':
        for i in range(8):
            a=-pi/2+i*tau/8
            chest.plate([(.098*cos(a-.37),.003+.071*sin(a-.37),.317),
                         (.099*cos(a),.003+.075*sin(a),.324),
                         (.098*cos(a+.37),.003+.071*sin(a+.37),.317),
                         (.108*cos(a),.003+.079*sin(a),.269+.007*cos(a))],(0,0,.002),'team')
        chest.loft([(0,.001,.602,.061,.052),(-.002,0,.615,.059,.048),
                    (0,.001,.628,.044,.039),(0,.003,.642,.039,.034)],'team',13,OPEN)
        for s in (-1,1):
            chest.plate([(-.003,-.045,.618),(.012*s,-.053,.616),(.035*s,-.070,.554),
                         (.017*s,-.067,.539),(.002*s,-.064,.578)],(0,.003,0),'team')
        strap=[(-.059,-.042,.612),(-.030,-.059,.559),(.021,-.064,.488),(.062,-.040,.424)]
        drape(chest,[[p,(p[0]+.013,p[1]-.002,p[2])] for p in strap],'hide')
    else:
        # Radial wool falls in pleats off the brooch; the short right hem frees the throwing arm.
        cape=[]
        for w,d,z in ((.047,.039,.637),(.101,.062,.608),(.131,.076,.562),
                      (.137,.087,.482),(.151,.100,.389)):
            row=[]
            for j in range(12):
                a=-.42+4.02*j/11
                wave=.007*cos(7*a)*(w/.14)
                tail=max(0,sin(a))*.056*(.64-z)/.25
                row.append(((w+wave)*cos(a),.013+(d+wave)*sin(a),z-tail+.050*(1-sin(a))*(.64-z)/.25))
            cape.append(row)
        drape(chest,cape,'ochre')
        lining=[[(x*.98,y-.002,z-.003) for x,y,z in row] for row in cape[-3:]]
        drape(chest,[list(reversed(row)) for row in lining],'team')
        # Crossing folds continue round the clavicles, down toward the right-arm brooch.
        chest.loft([(0,0,.592,.103,.055),(0,.003,.605,.097,.058),
                    (0,.004,.619,.066,.045),(0,.002,.634,.043,.037)],'ochre',14,OPEN)
        chest.jewel((-.069,-.040,.611),(.016,.009,.014),'gilt')
        chest.loft([(0,.001,.410,.080,.056),(0,0,.429,.077,.054),
                    (0,0,.438,.077,.054)],'team',16,OPEN)
        chest.plate([(.035,-.051,.422),(.058,-.047,.425),(.072,-.064,.300),
                     (.048,-.071,.279),(.039,-.067,.334)],(0,.002,0),'team')
    y=.001
    chest.loft([(0,y,.405,.087,.063),(0,y,.418,.086,.063)],'welt',16,OPEN)
    chest.plate([(-.013,-.063,.403),(.013,-.063,.403),(.013,-.063,.419),(-.013,-.063,.419)],
                (0,.004,0),'gilt')
    chest.plate([(-.008,-.066,.406),(.008,-.066,.406),(.008,-.066,.416),(-.008,-.066,.416)],
                (0,.002,0),'hide')
    if kind!='militia':
        x=-.070
        chest.loft([(x,-.031,.359,.020,.013),(x,-.036,.367,.023,.017),
                    (x,-.035,.398,.021,.016),(x,-.032,.406,.016,.011)],'hide',8)
        chest.plate([(x-.019,-.048,.400),(x+.018,-.048,.401),(x+.015,-.054,.387),
                     (x-.005,-.056,.384),(x-.018,-.052,.388)],(0,.002,0),'welt')


def build_foot(kind):
    from common_utils import make_pbr_material
    from gen_elite_infantry import perform
    from unit_motion import animate_unit

    mesh=UnitMesh(kind)
    pigments(mesh)
    surfaces=BASE_PROFILE | {tag:entry[1] for tag,entry in COLORS.items()}
    for tag,source,profile in (('ringmail','iron','mail'),('gambeson','ochre','quilt'),
                               ('earthcloth','welt','cloth'),('boot','welt','leather'),
                               ('hairshade','beard','hair')):
        mesh.palette[tag]=mesh.palette[source]
        surfaces[tag]=profile
    # The garment colors must stay readable underneath the blue heraldic cloth.
    for tag,rgb in (('gambeson',(.41,.203,.062)),('boot',(.121,.072,.039)),
                    ('earthcloth',(.144,.111,.072)),('ringmail',(.29,.263,.221)),
                    ('hairshade',(.166,.086,.047))):
        mesh.palette[tag]=make_pbr_material('M9 '+tag,(*rgb,1))
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chest',(0,0,.382),'Root')
    mesh.bone('Head',(0,0,.642),'Chest')
    foot_legs(mesh,kind)
    foot_arms(mesh,kind,GRIPS[kind])
    foot_coat(mesh,kind)
    first_head_face=len(mesh.faces)
    foot_head(mesh,kind)
    for i in range(first_head_face,len(mesh.faces)):
        if mesh.face_materials[i]=='pewter':
            mesh.face_materials[i]='helmsteel'
    mesh.palette['helmsteel']=mesh.palette['pewter']
    surfaces['helmsteel']='armour'
    infantry_equipment(mesh,kind,GRIPS[kind])
    rig=mesh.assemble()
    model=next(obj for obj in rig.children if obj.type=='MESH')
    finish_military_pbr(model,[surfaces[tag] for tag in mesh.face_materials])
    if kind=='skirmisher':
        perform(rig,kind)
    else:
        animate_unit(rig,kind,False)


# Infantry equipment


def foot_blade(brush, hand):
    from mathutils import Vector

    axis = Vector((-.14, -.18, -.973)).normalized()
    side = Vector((1, -.20, -.105)).normalized()
    side = (side - axis * side.dot(axis)).normalized()
    flat = axis.cross(side)
    grip = Vector(hand)
    guard = grip + axis * .035
    brush.rod(grip - axis*.043, guard, .010, .010, 'welt', 8)
    brush.jewel(grip - axis*.051, (.016,.011,.017), 'pewter')
    for sign in (-1, 1):
        bend = guard + sign*side*.031
        brush.rod(guard, bend, .008, .0065, 'silver', 6)
        brush.rod(bend, guard + sign*side*.041 + axis*.007, .0065,.005, 'pewter', 6)
    # Four distinct steel planes keep a central highlight along the blade.
    rings = [[guard + axis*t + offset for offset in
              (side*w, flat*d, -side*w, -flat*d)]
             for t,w,d in ((.001,.011,.0045),(.022,.014,.0045),
                           (.204,.011,.0035),(.251,.008,.003),(.271,.0007,.0006))]
    first = len(brush.mesh.face_materials)
    brush.sections(rings,'pewter')
    for row in range(len(rings)-1):
        for side in (0,3):
            brush.mesh.face_materials[first+1+row*4+side]='silver'


def foot_spear(brush, heel, tip, radius, ash='buff'):
    from mathutils import Vector

    heel, tip = Vector(heel), Vector(tip)
    axis = (tip-heel).normalized()
    width = Vector((1,-.18,.04))
    width = (width - axis*axis.dot(width)).normalized()
    flat = axis.cross(width)
    head_length = min(.089, (tip-heel).length*.125)
    collar = tip-axis*head_length
    brush.rod(heel, collar, radius*.83,radius,ash,8)
    brush.rod(heel, heel+axis*(radius*3), radius*.96,radius, 'pewter',7)
    brush.rod(collar-axis*.016, collar, radius*1.14,radius*1.27,'steelblue',7)
    rings = [[collar+axis*t+u for u in (width*w,flat*d,-width*w,-flat*d)]
             for t,w,d in ((0,radius*.88,radius*.72),
                           (head_length*.36,radius*2.36,radius*.75),
                           (head_length,radius*.07,radius*.07))]
    brush.sections(rings, 'silver')


def infantry_shield(brush, hand, kind):
    from math import cos, sin, tau
    from mathutils import Vector

    roundel = kind == 'skirmisher'
    kite = kind == 'militia'
    # The ridge bows away from the hand; the wooden backing and straps remain
    # visible from behind. Units face -Y and carry shields on their left.
    center = Vector(hand) + Vector((.020,-.022,.028 if kite else .010))
    across = Vector((.82,.572,0)).normalized()
    forward = Vector((across.y,-across.x,0))
    up = Vector((0,0,1))
    w, h = (.137,.141) if roundel else ((.099,.189) if kite else (.074,.109))

    def at(x,z,depth=0):
        bow = .020*(1 - (x*x+z*z)) if roundel else .021*(1-abs(x))
        return center + across*(w*x) + up*(h*z) + forward*(.028+bow+depth)

    outline = [(cos(i*tau/22),sin(i*tau/22)) for i in range(22)] if roundel else [
        (0,1),(.60,.956),(.96,.81),(1,.56),(.91,.19),
        (.67,-.40),(.31,-.82),(0,-1),(-.31,-.82),(-.67,-.40),
        (-.91,.19),(-1,.56),(-.96,.81),(-.60,.956)]
    def contour(scale,depth):
        return [at(x*scale,z*scale,depth) for x,z in outline]
    def panel(poly,tag,depth):
        # Winding is explicit on these open painted faces.
        vertices = [at(x,z,depth) for x,z in poly]
        facing = (vertices[1]-vertices[0]).cross(vertices[2]-vertices[0])
        if facing.dot(forward)<0:
            vertices.reverse()
        start = len(brush.mesh.vertices)
        brush.mesh.vertices.extend(vertices)
        brush.mesh.groups.setdefault(brush.bone,[]).extend(range(start,start+len(vertices)))
        brush.mesh.faces.append(tuple(range(start,start+len(vertices))))
        brush.mesh.face_materials.append(tag)

    brush.sections([contour(1,-.013),contour(1,-.001)],'bark',(True,False))
    brush.sections([contour(1,-.005),contour(.985,.001),contour(.931,.0028)],
                   'pewter' if roundel else 'gilt',(False,False))
    brush.sections([contour(.932,.0027),contour(.892 if roundel else .130,.0025)],
                   'madder' if roundel else 'team',(False,False))
    factor = .892 if roundel else .13
    for i in range(len(outline)):
        a,b = outline[i],outline[(i+1)%len(outline)]
        panel([(factor*a[0],factor*a[1]),(factor*b[0],factor*b[1]),(0,0)],
              'madder' if roundel else 'team',.0025)
    if roundel:
        for j in range(4):
            a = tau*j/4+.30
            for segment in [[(.22,.05),(.43,.22),(.73,.15),(.45,.32)],
                            [(.45,.32),(.73,.15),(.82,-.04),(.77,.24),(.54,.40)]]:
                panel([(x*cos(a)-z*sin(a),x*sin(a)+z*cos(a)) for x,z in segment],
                      'team',.006)
        boss = at(0,0,.005)
        brush.rod(boss, boss+forward*.012,.040,.041,'gilt',12)
        brush.rod(boss+forward*.012,boss+forward*.028,.038,.029,'steelblue',12)
        brush.rod(boss+forward*.028,boss+forward*.036,.029,.012,'pewter',12)
    elif kite:
        for s in (-1,1):
            panel([(0,.53),(s*.88,.13),(s*.83,-.074),(0,.291)],'quill',.0035)
    else:
        panel([(0,.50),(.106,.30),(.048,.01),(0,-.17),(-.048,.01),(-.106,.30)],
              'quill',.0035)
        for s in (-1,1):
            panel([(s*.01,-.021),(s*.14,.18),(s*.31,.202),(s*.40,.087),
                   (s*.34,-.036),(s*.27,.045),(s*.17,.044),(s*.046,-.082)],
                  'quill',.0041)
        panel([(-.165,-.13),(.165,-.13),(.124,-.194),(-.124,-.194)],'gilt',.0049)
    for x,z in outline[::3]:
        brush.jewel(at(.966*x,.966*z,.004),(.0033,.0030,.0036),'silver')
    for z in (-.33,.30):
        brush.rod(at(-.52,z,-.017),at(.43,z-.032,-.021),.006,.006,'hide',5)
    if roundel:
        for x,slant in ((-.52,-.16),(.50,.17)):
            butt=at(x,-.77,-.023)
            tip=butt+across*slant*.22+up*(.353+x*.015)
            foot_spear(brush,butt,tip,.0046,'bark')


def infantry_equipment(mesh, kind, grips):
    from mathutils import Vector

    right, left = map(Vector,grips)
    weapon = mesh.brush('Fore.R')
    infantry_shield(mesh.brush('Fore.L'),left,kind)
    if kind == 'militia':
        foot_blade(weapon,right)
    elif kind == 'spearman':
        axis=Vector((-.029,-.039,1)).normalized()
        foot_spear(weapon,right-axis*(right.z-.034),right+axis*(.855-right.z),.009)
    else:
        mesh.bone('Javelin',right,'Fore.R')
        axis=Vector((-.04,-.977,.21)).normalized()
        foot_spear(mesh.brush('Javelin'),right-axis*.263,right+axis*.402,.0065,'bark')


FOOT = ('militia', 'spearman', 'skirmisher')
MOUNTED = ('scout_cavalry', 'knight', 'cavalry_archer')


def export_unit(directory, unit):
    reset_scene()
    if unit in FOOT:
        build_foot(unit)
    else:
        from m9_cavalry_helpers import build_mounted
        build_mounted(unit, finish_military_pbr)
    export_glb(str(directory / (unit + '.glb')), rigid_parts=unit in FOOT,
               export_yup=True, export_skins=True, export_animation_mode='ACTIONS',
               export_force_sampling=True, export_tangents=True, export_vertex_color='ACTIVE')


if __name__ == '__main__':
    output, only = generator_args()
    for unit in selected_assets(FOOT + MOUNTED, only, key=str):
        export_unit(output, unit)
