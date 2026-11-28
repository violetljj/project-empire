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


def adult_figure(kind, grips, dyes, sleeve, trousers, boot):
    """Shared seven-head M15 bind body. Equipment uses its measured hand contacts."""
    from unittest.mock import patch
    from gen_m15_highcraft_infantry_w2 import GRIPS, PIGMENTS, body
    reset_scene()
    m = UnitMesh(kind)
    pigments(m)
    palette = PIGMENTS | dyes
    profiles = BASE_PROFILE | {tag:spec[1] for tag,spec in COLORS.items()}
    for tag,(profile,rgb) in palette.items():
        m.palette[tag] = make_pbr_material('M18 '+tag,(*rgb,1.))
        profiles[tag] = profile
    with patch.dict(GRIPS, {kind:grips}):
        body(m,kind)
    # Only recolour the rest body's panels; gear uses the original palette names below.
    owner = {v:joint for joint,vertices in m.groups.items() for v in vertices}
    for i,(f,tag) in enumerate(zip(m.faces,m.face_materials)):
        joint = owner[f[0]]
        if joint.startswith('Hand.'):
            m.face_materials[i] = 'skin'
        elif tag == 'mail':
            m.face_materials[i] = sleeve
        elif joint.startswith('Thigh.'):
            m.face_materials[i] = trousers
        elif joint.startswith('Shin.') and tag != 'black':
            m.face_materials[i] = boot
    # Recessed planar eyes and cast brow, with an actual cheek and nose silhouette.
    start,first_face = len(m.vertices),len(m.faces)
    face(m.brush('Head'),kind!='jaguar_warrior')
    for v in m.vertices[start:]:
        v.x *= .584
        v.y = (v.y-.003)*.66-.004
        v.z = .840+(v.z-.528)*.82
    for i in range(first_face,len(m.faces)):
        if m.face_materials[i]=='eye':
            m.face_materials[i]='blush'
    return m, profiles


def finish_adult(m,profiles,grips,swatch=None):
    from unittest.mock import patch
    import pbr_craft as pbr
    from m15_humanoid_craft import garment_uv, refine, team_surface
    from m15_humanoid_motion import smooth_skin
    rig=m.assemble()
    model=rig.children[0]
    surfaces=refine(model,[profiles[tag] for tag in m.face_materials])
    with patch.object(pbr,'face_uv',garment_uv), patch.object(pbr,'swatch',swatch or pbr.swatch):
        pbr.finish_pbr(model,surfaces,texture_size=1024)
    team_surface(model,surfaces)
    root=rig.data.bones['Root'].head_local
    rig['m15_chin']=tuple(root+Vector((0,-.026,.840)))
    rig['m15_crown']=tuple(root+Vector((0,.004,.980)))
    smooth_skin(rig,m.name,{side:root+p for side,p in grips.items()},Vector((0,0,0)))
    return rig


def export_adult(directory,kind):
    from m15_humanoid_motion import ground_export
    path=directory/(kind+'.glb')
    export_glb(str(path),export_animation_mode='ACTIONS',export_skins=True,
               export_force_sampling=True,export_vertex_color='ACTIVE',export_tangents=True)
    ground_export(path,kind)


def king():
    from m15_humanoid_craft import bead, piping
    grips={'R':Vector((-.151,-.094,.459)),'L':Vector((.151,-.058,.437))}
    dyes={'velvet':('silk',(.032,.065,.19)), 'ermine':('fur',(.84,.77,.62)),
          'seal':('fur',(.052,.037,.031)), 'ruby':('glazed_tile',(.43,.022,.045))}
    m,profiles=adult_figure('king',grips,dyes,'mail','navy','darkleather')
    m.bone('Mantle',(0,.008,.798),'Chest')
    head,chest,cloak=(m.brush(k) for k in ('Head','Chest','Mantle'))
    # Model the crown in register with the brow. Two rolled rims contain red cabochons.
    head.loft([(0,.004,.946,.057,.067),(0,.005,.957,.058,.066),(0,.006,.970,.048,.056),
               (0,.006,.979,.032,.039),(0,.008,.983,.014,.018)],'velvet',36)
    for z,w,d in ((.939,.061,.069),(.958,.060,.068)):
        loop=[(w*cos(i*tau/48),.004+d*sin(i*tau/48),z) for i in range(49)]
        piping(head,loop,.0035,'gold',8)
    head.loft([(0,.004,.938,.060,.068),(0,.004,.959,.059,.067)],'brass',40,OPEN)
    for i in range(10):
        a=-pi/2+i*tau/10
        n=Vector((cos(a),sin(a),0)); u=Vector((-sin(a),cos(a),0))
        p=Vector((.060*cos(a),.004+.068*sin(a),.954))
        h=.032 if i%2==0 else .023
        outline=[(-.012,0),(-.008,.33),(-.014,.54),(-.012,.72),(-.006,.59),
                 (0,1.18),(.006,.59),(.012,.72),(.014,.54),(.008,.33),(.012,0)]
        head.plate([p+u*x+Vector((0,0,t*h))+n*.003*t for x,t in outline],n*.003,'gold')
        bead(head,p+n*.002+Vector((0,0,-.005)),(.0045,.0045,.006),'ruby',8)
    # Hair lies over the occiput and sweeps down into a divided, salt-and-pepper beard.
    for i in range(17):
        a=-.24+(pi+.48)*i/16
        x,y=.048*cos(a),.055*sin(a)
        head.loft([(x*.88,y*.92,.840+.012*sin(3*a),.006,.007),
                   (x*1.06,y,.858,.010,.012),(x*1.08,y,.886,.013,.014),
                   (x*1.07,y,.910,.013,.013),(x,y,.939,.012,.013)],'seal',10)
    for i in range(11):
        x=(i-5)/5
        y=-.073+.033*x*x
        head.loft([(x*.031,y+.007,.815+.042*abs(x),.001,.002),
                   (x*.038,y-.002,.837+.027*abs(x),.008,.009),
                   (x*.041,y-.005,.854+.023*x*x,.011,.012),
                   (x*.045,y,.871+.018*x*x,.009,.008)],'seal' if i%4 else 'salt',9)
    # Blackened steel articulated cuirass, overlapping faulds and chased gold ridges.
    levels=[(.503,.089,.060),(.550,.084,.054),(.602,.087,.057),(.680,.108,.066),
            (.740,.122,.073),(.776,.117,.061),(.800,.088,.050)]
    chest.loft([(0,.003,z,w,d) for z,w,d in levels],'iron',40)
    for j in range(-3,4):
        t=j/4
        piping(chest,[(t*w,-d*(1-t*t)**.5-.0005,z) for z,w,d in levels[1:-1]],.0015,'brass',5)
    for i in range(4):
        z=.442+.026*i; w=.104-.003*i
        chest.loft([(0,.002,z,w,.068),(0,.002,z+.010,w,.068),(0,.002,z+.029,w-.005,.062)],'steel',32,OPEN)
        piping(chest,[(w*cos(a),.002+.068*sin(a),z+.002) for a in [j*tau/40 for j in range(41)]],.0018,'brass',6)
    chest.loft([(0,.002,.290,.122,.078),(0,.003,.376,.113,.071),
                (0,.002,.471,.100,.064),(0,.002,.512,.095,.061)],'navy',40,OPEN)
    for j in range(4):
        y=-.081+.008*cos(j)
        for sign in (-1,1):
            x=sign*(.015+j*.021)
            piping(chest,[(x,y+.5*x*x,.294),(x*.93,y+.008,.380),(x*.8,-.063,.450)],.0017,'gold',6)
    # The long mantle is open in front, with gravity folds that broaden towards the train.
    def cloth(a,t):
        w=.107+.123*t**.66
        d=.063+.093*t
        fold=(.002+.010*t)*(cos(13*a+2*t)+.28*cos(7*a-3*t))
        sag=.016*sin(a)*t+.006*cos(9*a)*t
        return Vector(((w+fold)*cos(a),.020+(d+fold)*sin(a),.796-.735*t-sag))
    angles=[-.84+(pi+1.68)*i/72 for i in range(73)]
    def layer(t): return [cloth(a,t) for a in angles]
    drape(cloak,[layer(t/20) for t in range(20)]+[layer(.976)],'velvet')
    drape(cloak,[layer(.976),layer(1)],'gold')
    for a in (angles[0],angles[-1]):
        for delta,tag,rad in ((0,'gold',.003),(.035,'brass',.0018)):
            piping(cloak,[cloth(a+delta*(1 if a<0 else -1),j/32) for j in range(33)],rad,tag,7)
    # The pale shoulder fur is shaped as deep scallops; its dark ermine tips are separate tufts.
    def fur(a,t):
        r=.057+.139*(1-(1-t)**2.7)
        d=.055+.082*(1-(1-t)**1.7)
        return Vector((r*cos(a),.006+d*sin(a),
                       .840-.128*t+.036*sin(pi*t)*cos(a)**2
                       +.007*cos(11*a)*t-.012*max(0,sin(a))*t))
    fa=[-1.12+(pi+2.24)*i/60 for i in range(61)]
    drape(chest,[[fur(a,t/8) for a in fa] for t in range(9)],'ermine')
    for r in range(3):
        for j in range(13+r*4):
            a=-1.02+(pi+2.04)*(j+.3*(r%2))/(12+r*4)
            p=fur(a,.32+.275*r)
            n=Vector((cos(a),sin(a),.5))*.002
            lat=Vector((-sin(a),cos(a),0))
            down=Vector((.004*cos(a),.004*sin(a),-.009))
            chest.plate([p+n-lat*.0025,p+n+lat*.0025,p+n+down*.7+lat*.0016,p+n+down],n*.18,'seal')
    for s,side in ((-1,'R'),(1,'L')):
        # Chased vambraces cover the riding gloves, with a turned brass lip at the wrist.
        fore=m.brush('Fore.'+side)
        elbow=m.bones['Fore.'+side][0]; palm=grips[side]
        along=(palm-elbow).normalized()
        u=along.cross(Vector((0,1,0))).normalized(); v=along.cross(u)
        for tt,tag in ((((.29,.039),(.34,.041),(.52,.039),(.71,.032),(.84,.028)),'iron'),
                       (((.32,.042),(.345,.042)),'brass'),(((.79,.030),(.835,.030)),'gold')):
            fore.sections([[elbow.lerp(palm,t)+w*(u*cos(a)+v*sin(a))
                            for a in (j*tau/24 for j in range(24))] for t,w in tt],tag,OPEN)
    chain=[(.085*cos(t),-.075-.008*sin(t),.788-.034*sin(t)) for t in [j*pi/24 for j in range(25)]]
    piping(chest,chain,.003,'gold',8)
    for i,p in enumerate(chain[::3]):
        bead(chest,p,(.005,.0035,.005),'gold',8)
    # A pointed ceremonial sword is keyed to the hand actually gripping its leather hilt.
    grip=grips['R']
    m.bone('Weapon',grip,'Hand.R')
    hand=m.brush('Weapon')
    tip=grip+Vector((-.033,-.019,-.420))
    guard=grip+Vector((-.002,-.001,-.043))
    hand.sections([[q+Vector((w,0,0)),q+Vector((0,-d,0)),q-Vector((w,0,0)),q+Vector((0,d,0))]
                   for q,w,d in ((guard,.014,.004),(guard.lerp(tip,.12),.014,.0037),
                                (guard.lerp(tip,.87),.008,.0028),(tip,.0005,.0005))],'silver')
    for s in (-1,1):
        piping(hand,[guard,guard+Vector((s*.022,0,.004)),guard+Vector((s*.040,0,-.002))],.004,'gold',9)
    hand.rod(guard,grip+Vector((0,0,.030)),.007,.006,'darkleather',12)
    bead(hand,grip+Vector((0,0,.038)),(.010,.009,.013),'gold')
    # Broad team-colour panel at the front, embroidered with a repeated stylised lily.
    def panel(t,u):
        return Vector((u*(.039+.016*t),-.070-.014*t+.008*u*u,.508-.210*t))
    drape(chest,[[panel(j/12,u/4) for u in range(-4,5)] for j in range(13)],'team')
    for sign in (-1,1):
        piping(chest,[panel(j/10,sign) for j in range(11)],.002,'gold',6)
    for t in (.26,.58,.85):
        axis=panel(t,0)-Vector((0,.002,0))
        for s in (-1,1):
            piping(chest,[axis+Vector((s*x,0,z)) for x,z in ((0,-.012),(.002,0),(.010,.009),(.012,.005))],.002,'gold',6)
        piping(chest,[axis+Vector((0,0,z)) for z in (-.012,.013)],.0024,'gold',6)
    rig=finish_adult(m,profiles,grips)
    animate_unit(rig,'king',False)
    train=rig.pose.bones['Mantle']
    for name,beats in (('idle',((1,0),(25,.9),(49,0))),('walk',((1,0),(7,3.3),(13,0),(19,-3.3),(25,0)))):
        rig.animation_data.action=bpy.data.actions[name]
        for frame,roll in beats:
            train.rotation_euler=(radians(abs(roll)*.5),radians(roll),0)
            train.keyframe_insert(data_path='rotation_euler',frame=frame,group='Mantle')
    rig.animation_data.action=None
    for joint in rig.pose.bones: joint.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)
    return rig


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
    if kind=='king':
        return king()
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
    return rig


if __name__=='__main__':
    directory,only = generator_args(default_directory='.')
    for name in selected_assets(('king','spearman'),only,key=str):
        build(name)
        if name=='king':
            export_adult(directory,name)
            continue
        export_glb(str(directory/(name+'.glb')),rigid_parts=True,export_animation_mode='ACTIONS',
                   export_skins=True,export_force_sampling=False,export_tangents=True,export_vertex_color='ACTIVE')
