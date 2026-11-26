"""Crowned sovereign and household spearman in the western hero figure scale."""

import os
import sys
from math import cos, pi, radians, sin, tau

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from hero_figures import BASE_PROFILE, COLORS, OPEN, braid, drape, face, limbs, pigments
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh
from unit_motion import animate_unit


def doublet(b, royal):
    b.loft([(0,.004,.287,.112,.079),(0,.004,.340,.105,.080),(0,-.003,.385,.111,.084),
            (0,-.005,.453,.140,.096),(0,0,.479,.141,.087),(0,0,.508,.081,.066),
            (0,0,.540,.055,.053)],'team' if royal else 'steelblue',14)
    b.loft([(0,.005,.331,.109,.084),(0,.004,.351,.109,.085)],'welt',14,OPEN)
    b.plate([(-.021,-.082,.333),(.021,-.082,.333),(.019,-.084,.354),(-.019,-.084,.354)],
            (0,.005,0),'gilt')


def crown(b):
    # The coronet surrounds a garnet velvet cap. Individual trefoils keep open sky between them.
    b.loft([(0,0,.632,.090,.082),(0,.002,.664,.095,.086),(0,.003,.694,.078,.072),
            (0,.004,.706,.042,.043)],'madder',14)
    b.loft([(0,0,.639,.097,.091),(0,0,.644,.101,.094),(0,0,.651,.097,.091),
            (0,0,.664,.098,.091),(0,0,.671,.102,.094)],'gilt',16,OPEN)
    for i in range(8):
        a = -pi/2+i*tau/8
        out = Vector((cos(a),sin(a),0))
        along = Vector((-sin(a),cos(a),0))
        foot = Vector((.092*cos(a),.087*sin(a),.665))
        height = 1.0 if i%2==0 else .72
        curve = [(-.013,0),(-.010,.019),(-.024,.034),(-.020,.044),(-.008,.040),
                 (0,.071),(.008,.040),(.020,.044),(.024,.034),(.010,.019),(.013,0)]
        points = [foot+along*x+out*z*.10+Vector((0,0,z*height)) for x,z in curve]
        b.plate(points,out*.006,'gilt')
        b.jewel(foot+out*.007+Vector((0,0,-.011)),(.009,.009,.008),
                'ruby' if i%2==0 else 'sapphire')
    # Swept side locks and a parted, grey-gold beard frame the exposed royal face.
    for side in (-1,1):
        b.loft([(side*.072,.000,.531,.018,.025),(side*.084,.008,.559,.023,.032),
                (side*.086,.014,.605,.021,.041),(side*.071,.013,.644,.025,.055)],'salt',7)
        b.loft([(side*.022,-.066,.498,.013,.018),(side*.036,-.064,.522,.030,.028),
                (side*.049,-.060,.548,.029,.034),(side*.068,-.046,.581,.016,.029)],'salt',6)


def king_mantle(mesh):
    b = mesh.brush('Mantle')
    rows = []
    for radius,depth,drop,fold in ((.102,.077,.504,.002),(.163,.101,.455,.007),
                                     (.157,.137,.350,.010),(.175,.163,.209,.013),
                                     (.192,.203,.044,.017),(.194,.211,.027,.018)):
        row = []
        for i in range(21):
            a = -.64+(pi+1.28)*i/20
            trail = max(0,sin(a))
            ripple = fold*(cos(9*a)+.22*sin(4*a))
            # A parting at the front exposes the tunic; the central train kisses the ground.
            z = drop + (1-drop/.51)*(.046*(1-trail)-.019*trail+.007*cos(7*a))
            row.append(((radius+ripple)*cos(a),.016+(depth+ripple)*sin(a),z))
        rows.append(row)
    drape(b,rows[:-1],'regal_red')
    drape(b,rows[-2:],'gilt')
    for j in (0,-1):
        edge = [row[j] for row in rows]
        braid(b,edge,.0045,'gilt')
    chest = mesh.brush('Chest')
    # A flecked ermine capelet overlaps the moving fold at its shoulder joint.
    fur = []
    for rx,ry,z in ((.073,.063,.523),(.139,.089,.498),(.163,.105,.472)):
        fur.append([(rx*cos(a),ry*sin(a),z+.012*cos(2*a)) for a in
                    [-1.18+(pi+2.36)*i/18 for i in range(19)]])
    drape(chest,fur,'quill')
    for i in range(1,18,2):
        x,y,z = fur[-1][i]
        chest.jewel((x*.99,y*.99,z+.005),(.003,.004,.008),'ebony')
    braid(chest,[(-.102,-.075,.492),(-.076,-.101,.468),(0,-.112,.450),
                 (.076,-.101,.468),(.102,-.075,.492)],.005,'gilt')
    chest.jewel((0,-.115,.445),(.018,.009,.023),'gilt')
    chest.jewel((0,-.122,.447),(.010,.006,.014),'ruby')


def king_regalia(mesh):
    b = mesh.brush('Chest')
    # Two edges of a long front surcoat open above the boots.
    rows = []
    for z,w,d in ((.347,.102,.080),(.253,.120,.099),(.146,.119,.106),(.117,.119,.107)):
        rows.append([(w*t,-d+.041*t*t-.006*cos(8*t),z+.012*t*t)
                     for t in (-1,-.72,-.42,0,.42,.72,1)])
    drape(b,rows[:-1],'team')
    drape(b,rows[-2:],'gilt')
    for i in (1,5):
        braid(b,[row[i] for row in rows],.0035,'quill')
    # A sheathed parade sword lies against the sovereign's hip.
    hip = Vector((.100,-.039,.340))
    toe = Vector((.151,-.025,.112))
    axis = (hip-toe).normalized()
    b.rod(toe,hip,.009,.017,'regal_red',6)
    b.jewel(toe,(.012,.013,.019),'gilt')
    b.rod(hip,hip+axis*.059,.009,.011,'welt',6)
    b.rod(hip+Vector((-.029,0,.005)),hip+Vector((.026,0,.015)),.006,.007,'gilt',6)
    b.jewel(hip+axis*.067,(.013,.014,.017),'gilt')
    # An open gold cage holds the red globe at the head of the sceptre.
    r = mesh.brush('Fore.R')
    p = Vector((-.169,-.105,.419))
    staff = Vector((-.13,-.14,.98)).normalized()
    top = p+staff*.193
    r.rod(p-staff*.125,top,.009,.011,'gilt',8)
    r.rod(p-staff*.056,p+staff*.055,.012,.013,'welt',7)
    r.jewel(p-staff*.127,(.014,.014,.016),'gilt')
    r.jewel(top+staff*.028,(.024,.023,.032),'ruby')
    for i in range(4):
        a = i*pi/2
        bulge = Vector((cos(a)*.028,sin(a)*.028,0))
        braid(r,[top,top+staff*.026+bulge,top+staff*.048+bulge*.65,top+staff*.065],.0045,'gilt')
    r.jewel(top+staff*.071,(.009,.010,.014),'gilt')


def guard_helm(b):
    # Brushed steel bowl and raised central rib; the shallow front brim leaves the eyes visible.
    rings = []
    for rx,ry,z in ((.113,.104,.627),(.113,.104,.633),(.096,.091,.643),
                    (.094,.086,.661),(.077,.068,.697),(.042,.040,.724),(.010,.012,.739)):
        rings.append([(rx*cos(a),.005+ry*sin(a),z+.013*max(0,-sin(a))+.004*cos(2*a))
                      for a in [i*tau/16 for i in range(16)]])
    b.sections(rings,'silver')
    ridge = [(0,-.090,.656),(0,-.066,.693),(0,-.031,.726),(0,0,.746),
             (0,.045,.718),(0,.078,.682),(0,.092,.649)]
    braid(b,ridge,.005,'pewter')
    for s in (-1,1):
        b.plate([(s*.091,-.034,.630),(s*.081,-.048,.607),(s*.070,-.043,.573),
                 (s*.064,-.013,.558),(s*.087,.022,.587),(s*.093,.031,.629)],
                (s*.005,0,0),'steelblue')
        b.jewel((s*.088,-.035,.620),(.006,.008,.005),'gilt')


def mail_and_shield(mesh):
    chest = mesh.brush('Chest')
    # Scalloped aventail links are broad enough to resolve around the neckline.
    chest.loft([(0,0,.453,.143,.100),(0,0,.479,.136,.090),(0,0,.509,.080,.067),
                (0,0,.536,.060,.056)],'steelblue',14,OPEN)
    for j in range(3):
        rx,ry,z = (.141-.018*j,.103-.012*j,.466+.016*j)
        for i in range(10):
            a = pi*(1.04+.095*i+.028*(j%2))
            c = Vector((rx*cos(a),ry*sin(a),z))
            across = Vector((-sin(a),cos(a),0))
            edge = [c-across*.011,c-across*.006+Vector((0,0,-.008)),
                    c+across*.004+Vector((0,0,-.009)),c+across*.010]
            # A ribbon catches one continuous highlight along each linked scallop.
            drape(chest,[edge,[p+Vector((.0003,-.0015,.003)) for p in edge]],'pewter')
    skirt = []
    for width,z in ((.106,.338),(.117,.289),(.121,.237),(.124,.221)):
        skirt.append([(width*cos(a),.004+(.094+.009*cos(7*a))*sin(a),z+.008*sin(5*a))
                      for a in [i*tau/14 for i in range(14)]])
    chest.sections(skirt,'steelblue',OPEN)
    tabard = []
    for w,y,z in ((.057,-.080,.497),(.077,-.104,.453),(.064,-.085,.357),
                  (.070,-.104,.269),(.063,-.108,.193)):
        tabard.append([(-w,y+.008,z),(0,y-.004,z-.009 if z<.20 else z),(w,y+.008,z)])
    drape(chest,tabard,'team')
    # Convex timber boards and painted fields meet along visible planks.
    b = mesh.brush('Fore.L')
    contour = [(-.096,.080),(-.070,.111),(0,.123),(.072,.110),(.101,.077),
               (.090,.013),(.065,-.052),(.015,-.128),(0,-.145),(-.060,-.081),(-.089,-.022)]
    def shield_point(x,z,depth):
        return (.171+x,-.145+.38*x+depth,.401+z)
    centers = [shield_point(0,0,-.043)]
    layers = [[shield_point(x*t,z*t,d) for x,z in contour] for t,d in
              ((.91,-.028),(.96,-.019),(1,-.012),(1,.002),(.96,.008))]
    # The painted quarters converge towards the raised central boss.
    for i in range(len(contour)):
        b.solid([centers[0],layers[0][i],layers[0][(i+1)%len(contour)]],[(0,1,2)],
                'team' if i not in (3,4,8,9) else 'bark')
    for a,c,mat in zip(layers,layers[1:],('bark','gilt','pewter','welt')):
        b.sections([a,c],mat,OPEN)
    b.solid(layers[-1],[tuple(range(len(contour)))],'bark')
    b.jewel(shield_point(0,.001,-.043),(.026,.014,.033),'pewter')
    for i in (0,2,4,6,8,10):
        x,z = contour[i]
        b.jewel(shield_point(x*.94,z*.94,-.026),(.004,.004,.004),'gilt')
    # An upright ornamental leaf silhouette balances the shield on the opposite side.
    r = mesh.brush('Fore.R')
    palm = Vector((-.169,-.105,.419))
    axis = Vector((-.075,-.13,.99)).normalized()
    neck = palm+axis*.337
    r.rod(palm-axis*.373,neck,.009,.008,'bark',7)
    r.rod(palm-axis*.373,palm-axis*.347,.010,.011,'pewter',7)
    r.rod(neck-axis*.015,neck+axis*.027,.012,.010,'pewter',8)
    base = neck+axis*.015
    right = Vector((.027,-.003,.001))
    outline = [base,base+axis*.039-right,base+axis*.108,base+axis*.039+right]
    bline = base+axis*.043
    r.solid(outline+[bline+Vector((0,-.010,0)),bline+Vector((0,.010,0))],
            [(i,(i+1)%4,j) for j in (4,5) for i in range(4)],'silver')


def build(kind):
    reset_scene()
    mesh = UnitMesh(kind)
    pigments(mesh)
    mesh.palette.update(regal_red=make_pbr_material('MAT_ROYAL_VELVET',(.354,.014,.028,1)),
                        ruby=make_pbr_material('MAT_ENAMEL_GARNET',(.60,.014,.036,1)),
                        sapphire=make_pbr_material('MAT_ENAMEL_LAPIS',(.018,.093,.270,1)))
    royal = kind=='king'
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chest',(0,0,.295),'Root')
    mesh.bone('Head',(0,0,.530),'Chest')
    chest,head = mesh.brush('Chest'),mesh.brush('Head')
    doublet(chest,royal)
    face(head,royal)
    if royal:
        mesh.bone('Mantle',(0,.012,.493),'Chest')
        crown(head)
        king_mantle(mesh)
        king_regalia(mesh)
    else:
        guard_helm(head)
        mail_and_shield(mesh)
    for index in mesh.groups['Head']:
        v = mesh.vertices[index]
        y,z = v.y,v.z-.535
        v.y = y*.990+z*.139-.017
        v.z = .544-y*.139+z*.990
    start = len(mesh.faces)
    limbs(mesh,kind,0)
    for i in range(start,len(mesh.faces)):
        if mesh.face_materials[i]=='oat':
            mesh.face_materials[i] = 'regal_red' if royal else 'steelblue'
    rig = mesh.assemble()
    profiles = BASE_PROFILE | {key:val[1] for key,val in COLORS.items()}
    profiles.update(gilt='gold' if royal else 'bronze',regal_red='cloth',sapphire='armour',ruby='armour',
                    silver='armour',pewter='armour',steelblue='armour')
    model = next(child for child in rig.children if child.type=='MESH')
    finish_pbr(model,[profiles[k] for k in mesh.face_materials])
    animate_unit(rig,kind,False)
    if royal:
        train = rig.pose.bones['Mantle']
        # The non-combat sovereign's command gesture lifts his sceptre with a short nod.
        rig.animation_data.action = bpy.data.actions['attack']
        for frame,gesture in ((1,0),(9,.72),(14,1),(18,.91),(29,0)):
            for joint,angles in (('Chest',(-4,0,-6)),('Head',(-4,0,8)),('Arm.R',(-28,-8,-9)),
                                 ('Fore.R',(-24,0,4)),('Arm.L',(-5,-5,4))):
                bone = rig.pose.bones[joint]
                bone.rotation_euler = [radians(v*gesture) for v in angles]
                bone.keyframe_insert(data_path='rotation_euler',frame=frame,group=joint)
        for clip,beats in (('idle',[(1,0),(13,.8),(25,0),(37,-.6),(49,0)]),
                            ('walk',[(1,0),(7,4),(13,0),(19,-4),(25,0)])):
            rig.animation_data.action = bpy.data.actions[clip]
            for frame,roll in beats:
                train.rotation_euler = (radians(abs(roll)*.45),radians(roll),0)
                train.keyframe_insert(data_path='rotation_euler',frame=frame,group='Mantle')
        rig.animation_data.action = None
        for bone in rig.pose.bones:
            bone.matrix_basis = Matrix.Identity(4)
        bpy.context.scene.frame_set(1)
    return rig


if __name__=='__main__':
    directory,only = generator_args(default_directory='.')
    for name in selected_assets(('king','spearman'),only,key=str):
        build(name)
        export_glb(str(directory/(name+'.glb')),rigid_parts=True,export_animation_mode='ACTIONS',
                   export_skins=True,export_force_sampling=False,export_tangents=True,export_vertex_color='ACTIVE')
