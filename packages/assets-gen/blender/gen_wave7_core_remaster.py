"""The opening settlement: articulated figures, woodland and harvestable outcrops."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
import bmesh
from mathutils import Vector
from random import Random

from building_craft import Joinery, palette
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr


def cooper_livery(mesh):
    from hero_figures import drape, work_axe
    head, chest = mesh.brush('Head'), mesh.brush('Chest')
    # Woven courses share a curled, elliptical brim; the front is lifted off the eyes.
    def brim(a,r,h):
        return (r*cos(a),.015+r*.88*sin(a),h+.023*max(0,-sin(a))**2+.009*cos(2*a+.62))
    for level,r in enumerate((.122,.135,.149)):
        rings=[[brim(i*tau/24,r+d,.654+level*.001+z) for i in range(24)]
               for d,z in ((-.007,.003),(.007,.001),(.007,-.002))]
        head.sections(rings,'ochre' if level==1 else 'oat',(False,False))
    head.loft([(0,.015,.682,.091,.087),(0,.015,.699,.088,.082)],'team',16,(False,False))
    for s in (-1,1):
        head.plate([(.062,.071,.692),(.083,.060,.689),(.116,.085+s*.010,.650),
                    (.116+s*.018,.113,.630+s*.009),(.096,.107,.643)],(0,.002,0),'team')
    # The split skirt has an ochre lining and a rolled edge underneath the tool pocket.
    rows=[]
    for z,w,y in ((.345,.090,-.088),(.282,.100,-.109),(.206,.105,-.123),(.175,.104,-.125)):
        rows.append([(w*t,y+.029*t*t+.004*cos(t*10),z+.014*t*t+.011*max(0,t))
                     for t in (-1,-.70,-.38,-.12,.03,.32,.71,1)])
    drape(chest,rows,'hide')
    drape(chest,[rows[-1],[(x,y-.001,z+.008) for x,y,z in rows[-1]]],'ochre')
    mesh.bone('WorkTool',(-.170,-.105,.419),'Fore.R')
    tool=mesh.brush('WorkTool')
    work_axe(tool)
    tool.plate([(-.17,-.205,.641),(-.17,-.162,.649),(-.17,-.148,.627),
                (-.17,-.200,.609)],(.031,0,0),'pewter')


def forester_cloak(mesh):
    from hero_figures import drape, ranger_tackle
    ranger_tackle(mesh)
    chest=mesh.brush('Chest')
    # The longer half of the riding cloak sweeps over the left hip. Keep the
    # silhouette open in front so the bow hand and string remain visible.
    rows=[]
    for row,(w,d,z) in enumerate(((.119,.102,.483),(.161,.119,.436),(.171,.149,.344),
                                   (.164,.169,.263),(.164,.171,.248))):
        band=[]
        for i in range(17):
            a=-.28+i*(pi+.59)/16
            fold=.003*row*cos(7*a+.27)
            band.append(((w+fold)*cos(a),.013+(d+fold)*sin(a),
                         z+.011*row*cos(a+.6)+.003*row*cos(5*a)))
        rows.append(band)
    drape(chest,rows[:4],'moss')
    drape(chest,rows[3:],'ochre')
    harness=[(-.102,-.067,.487),(-.057,-.103,.466),(0,-.112,.445),
             (.067,-.097,.416),(.104,-.061,.389)]
    drape(chest,[[tuple(Vector(p)+Vector((0,-.002,.008*s))) for p in harness] for s in (-1,1)],'welt')
    chest.jewel((-.057,-.108,.466),(.014,.006,.013),'gilt')
    for s in (-1,1):
        cuff=mesh.brush('Fore.'+('L' if s>0 else 'R'))
        elbow=Vector((.154,-.085,.407) if s>0 else (-.061,-.071,.406))
        palm=Vector((.169,-.195,.419) if s>0 else (.060,-.125,.419))
        for t in (.38,.66):
            cuff.rod(elbow.lerp(palm,t),elbow.lerp(palm,t+.06),.038-.014*t,.037-.014*t,
                     'ochre',8,(False,False))


def chevalier_tack(mesh):
    from gen_starter_units import sword
    from hero_figures import drape
    sword(mesh.brush('Fore.R',.395),-.169)
    # A convex heater shield comes to a low point; its painted chevron follows its camber.
    b=mesh.brush('Fore.L',.395)
    def face(u,v,lift=0):
        return (.179+u,-.159+.41*u+.023*(u/.109)**2-lift,.423+v)
    contour=[(-.104,.093),(-.078,.115),(0,.125),(.078,.115),(.104,.093),
             (.092,.001),(.058,-.084),(0,-.151),(-.058,-.084),(-.092,.001)]
    rings=[[face(u*r,v*r,lift) for u,v in contour] for r,lift in ((1,-.012),(1,0),(.92,.003))]
    b.sections(rings,'gilt',(True,False))
    b.solid(rings[-1]+[face(0,.004,.009)],[(i,(i+1)%10,10) for i in range(10)],'team')
    for s in (-1,1):
        b.plate([face(0,.069,.013),face(s*.082,-.008,.012),face(s*.073,-.041,.012),
                 face(0,.028,.013)],(0,.002,0),'quill')
    head=mesh.brush('HorseHead')
    rows=[]
    for y,z,w in ((-.346,.855,.045),(-.384,.859,.067),(-.424,.826,.061),
                  (-.463,.787,.044),(-.495,.750,.029),(-.524,.723,.008)):
        rows.append([(s*w,y,z-.021*s*s+.009*(1-s*s)) for s in (-1,-.5,0,.5,1)])
    drape(head,rows,'steelblue')
    drape(head,[[(x,y-.001,z+.002) for x,y,z in row[1:4]] for row in rows[1:]],'pewter')
    head.jewel((0,-.403,.853),(.015,.018,.008),'gilt')
    body=mesh.brush('Withers')
    for s in (-1,1):
        collar=[(s*.113,-.246,.621),(s*.139,-.270,.551),(s*.118,-.306,.482),
                (s*.061,-.331,.452),(0,-.342,.454)]
        drape(body,[[(x,y-.005,z+.011*edge) for x,y,z in collar] for edge in (-1,1)],'welt')
        for x,y,z in collar[1:4]:
            body.jewel((x,y-.011,z),(.010,.006,.011),'gilt')
        for i in range(5):
            y=.088+i*.032
            x=s*(.194+.016*sin(i*.63))
            body.plate([(x,y-.014,.532),(x,y,.551),(x,y+.014,.532),(x,y,.506)],
                       (.002,0,0),'quill' if i%2==0 else 'gilt')
    body.jewel((0,-.351,.450),(.023,.009,.030),'gilt')
    for name,indices in mesh.groups.items():
        if name.endswith('.lower'):
            foot=set(indices)
            for j,(poly,tag) in enumerate(zip(mesh.faces,mesh.face_materials)):
                if tag=='welt' and poly[0] in foot and max(mesh.vertices[k].z for k in poly)<.020:
                    mesh.face_materials[j]='pewter'


def build_hero(kind):
    from mathutils import Matrix, Quaternion
    from hero_figures import finish, human, pigments
    from hero_figures_mount import destrier
    from unit_mesh import UnitMesh
    from unit_motion import animate_unit
    mesh=UnitMesh(kind)
    mesh.bone('Root',(0,0,0))
    pigments(mesh)
    riding=kind=='knight'
    h=.395 if riding else 0
    if riding:
        destrier(mesh)
    human(mesh,kind,h)
    head_start=len(mesh.groups['Head'])
    {'villager':cooper_livery,'archer':forester_cloak,'knight':chevalier_tack}[kind](mesh)
    for i in mesh.groups['Head'][head_start:]:
        v=mesh.vertices[i]
        y,z=v.y,v.z-.535
        v.y,v.z=y*.990+z*.139-.017,.544-y*.139+z*.990
    rig=mesh.assemble()
    finish(mesh,rig)
    animate_unit(rig,kind,riding)
    rig.animation_data.action=bpy.data.actions['idle']
    chest=rig.pose.bones['Chest']
    for f,t in ((1,0),(13,1),(25,0),(37,.80),(49,0)):
        chest.scale=(1+.010*t,1+.014*t,1+.008*t)
        chest.keyframe_insert(data_path='scale',frame=f,group='Chest')
    if kind=='villager':
        # Roll the double-ended tool in the grip to present the hammer poll on the build strokes.
        rig.animation_data.action=bpy.data.actions['build']
        tool=rig.pose.bones['WorkTool']
        tool.rotation_mode='QUATERNION'
        for f,roll in ((1,0),(7,pi),(11,pi),(20,pi),(27,0)):
            tool.rotation_quaternion=Quaternion(Vector((0,-.42,.91)).normalized(),roll)
            tool.keyframe_insert(data_path='rotation_quaternion',frame=f,group='WorkTool')
    elif riding:
        rig.animation_data.action=bpy.data.actions['attack']
        saddle=rig.pose.bones['Withers']
        for f,k in ((1,0),(9,-.45),(14,1),(18,.72),(29,0)):
            saddle.location=(0,-.047*k,.010*abs(k))
            saddle.keyframe_insert(data_path='location',frame=f,group='Withers')
    rig.animation_data.action=None
    for bone in rig.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)
    return rig


def animal_motion(rig, stag):
    from math import acos, atan2, hypot
    from mathutils import Matrix
    scene, bones = bpy.context.scene, rig.pose.bones
    scene.render.fps = 24
    rig.animation_data_create()
    for bone in bones:
        bone.rotation_mode = 'XYZ'
    def key(joint, field, value, frame):
        setattr(bones[joint], field, value)
        bones[joint].keyframe_insert(field, frame=frame, group=joint)
    for clip, period in (('idle', 96), ('walk', 24 if stag else 20)):
        action = bpy.data.actions.new(clip)
        action.use_fake_user = True
        rig.animation_data.action = action
        for step in range(25):
            t = tau*(step%24)/24
            f = 1+period*step/24
            idle = clip=='idle'
            dip = ((1-cos(t))*.5)**(3.2 if stag else 1.25) if idle else 0.
            bob = 0. if idle else -.021+.010*cos(2*t)
            key('Root','location',(0,0,bob),f)
            breath = (.010 if idle else .006)*sin(2*t)
            key('Spine','scale',(1+breath,1,1+.6*breath),f)
            key('Spine','rotation_euler',(.065*dip if idle else .031*sin(2*t),0,0),f)
            nod = (1.25 if stag else 1.15)*dip - (.20*max(0,sin(t))**3 if stag else 0.)
            key('Neck','rotation_euler',(nod if idle else -.065*sin(2*t),0,
                                         (.28 if stag else .075)*sin(t) if idle else 0),f)
            key('Neck','location',(0,-.035*dip,-(.037 if stag else .066)*dip),f)
            key('Head','rotation_euler',((.32 if stag else .26)*dip+.04*sin(6*t)*dip,
                                        .028*sin(t),.065*sin(2*t)),f)
            for s, side in ((-1,'L'),(1,'R')):
                twitch = max(0.,sin(t+s*.69))**9*sin(6*t+s)
                key('Ear'+side,'rotation_euler',(.09*sin(t+s),s*.26*twitch,s*.18*twitch),f)
                if idle:
                    continue
                for front, name in ((True,'Fore'+side),(False,'Hind'+side)):
                    # Stance travels aft on flat hooves. In swing the knee folds and the toe lifts.
                    phase = t+(0 if s<0 else pi)+(0 if front else pi+.33)
                    swing = max(0.,-sin(phase))
                    hip,knee,ankle = [bones[j].bone.head_local for j in (name,name+'Shank',name+'Hoof')]
                    p,q = knee-hip,ankle-knee
                    dy = ankle.y-hip.y-(.090 if stag else .060)*cos(phase)
                    dz = ankle.z-hip.z-bob+(.081 if stag else .048)*swing**1.5
                    length = hypot(dy,dz)
                    cosine = (p.length_squared+length**2-q.length_squared)/(2*p.length*length)
                    upper = atan2(dy,-dz)-acos(max(-1.,min(1.,cosine)))
                    lower = atan2(dy-p.length*sin(upper),-dz-p.length*cos(upper))
                    u,v = upper-atan2(p.y,-p.z),lower-atan2(q.y,-q.z)
                    for joint,angle in ((name,u),(name+'Shank',v-u),(name+'Hoof',-.98*v-.17*swing)):
                        key(joint,'rotation_euler',(angle,0,0),f)
        rig.animation_data.action = None
        for bone in bones:
            bone.matrix_basis = Matrix.Identity(4)
    scene.frame_set(1)


def build_animal(kind):
    import gen_wave4_animals as flock
    from common_utils import make_pbr_material
    stag = kind=='deer'
    m = flock.AnimalMesh(kind)
    paints = dict(flock.PALETTE)
    if not stag:
        paints.update(umber=('9d816e','fur'),muzzle=('bf8b7e','skin'),honey=('baa17e','fleece'))
    for tag,(code,_) in paints.items():
        rgb = [int(code[i:i+2],16)/255 for i in (0,2,4)]
        linear = [v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
        m.palette[tag] = make_pbr_material('MAT_'+tag,(*linear,1))
    m.bone('Root',(0,0,0))
    m.bone('Spine',(0,.06,.46 if stag else .36),'Root')
    m.bone('Neck',(0,-.153,.483 if stag else .389),'Spine')
    m.bone('Head',(0,-.284,.738) if stag else (0,-.251,.457),'Neck')
    body,head = m.brush('Spine'),m.brush('Head')
    if stag:
        flock.stag_hide(body)
        for row in range(3):
            for j in range(9-row):
                y = -.148+j*.045+.023*row
                a = .99-.32*row+.11*sin(j*1.7+row)
                for s in (-1,1):
                    flock.dapple(body,y+.005*s,pi-a if s<0 else a,.010+.003*cos(j),.017+.004*sin(j))
        flock.tube(body,[(0,.262,.525,.041,.037),(0,.317,.539,.043,.035),
                         (0,.356,.521,.026,.023),(0,.379,.478,.006,.010)],'cream',8)
    else:
        flock.fleece_body(body)
        # Cream outer fleece gives way to warmer locks around the belly and haunch.
        fleece_count = len(m.vertices)
        for s in (-1,1):
            for j in range(8):
                y = -.132+j*.054
                a = .29+.53*(j%2)+.12*sin(j)
                a = pi-a if s<0 else a
                c = flock.surface(flock.EWE,y,a)
                n = Vector((cos(a),0,sin(a)))
                arc = [c+n*.022+Vector((0,-.030,.012)),c+n*.037+Vector((0,-.008,.007)),
                       c+n*.035+Vector((0,.016,-.001)),c+n*.023+Vector((0,.021,-.014))]
                flock.tube(body,[(*p,r,r*.65) for p,r in zip(arc,(.006,.011,.008,.002))],
                           'wooltip' if j%3 else 'fleece',3)
        flock.tube(body,[(0,.265,.39,.050,.053),(0,.330,.37,.055,.059),
                         (0,.352,.32,.039,.045),(0,.333,.28,.017,.019)],'honey',7)
    flock.face(head,stag)
    if stag:
        # Ivory tear stripes curve under each eye; a russet crest follows the nape.
        for s in (-1,1):
            stripe=[(s*x,y,z,w,w*.54) for x,y,z,w in
                    ((.074,-.312,.767,.003),(.073,-.338,.757,.006),(.061,-.368,.744,.005),
                     (.049,-.39,.735,.002))]
            flock.tube(head,stripe,'cream',5)
        for j in range(6):
            y,z=-.128-.020*j,.558+.033*j
            flock.tube(head,[(0,y,z,.020,.015),(0,y+.008,z+.031,.014,.010),
                             (0,y+.022,z+.040,.002,.002)],'saddle',5)
    face_ids = list(m.groups['Head'])
    for s,side in ((-1,'L'),(1,'R')):
        m.bone('Ear'+side,(s*.056,-.284,.786) if stag else (s*.077,-.247,.493),'Head')
        if stag: flock.antler(head,s)
    flock.legs(m,stag,'Root')
    for name in ('ForeL','ForeR','HindL','HindR'):
        x,y,_ = m.bones[name][0]
        m.bone(name+'Hoof',(x,y+(.011 if name.startswith('Fore') else .037),.033),name+'Shank')
    rig = m.assemble()
    obj = rig.children[0]
    groups = obj.vertex_groups
    for bone in m.bones:
        if bone not in groups: groups.new(name=bone)
    def blend(i, old, new, amount):
        w = min(1.,max(0.,amount))
        if w:
            groups[old].add([i],1-w,'REPLACE')
            groups[new].add([i],w,'REPLACE')
    for i in face_ids:
        x,y,z = m.vertices[i]
        if abs(x)>(.058 if stag else .081) and y>(-.284 if stag else -.268) and z>(.785 if stag else .412):
            blend(i,'Head','Ear'+('L' if x<0 else 'R'),(abs(x)-(.058 if stag else .081))/.035)
        else:
            blend(i,'Head','Neck',(.715-z)/.12 if stag else (y+.252)/.065)
    for name in ('ForeL','ForeR','HindL','HindR'):
        k = m.bones[name+'Shank'][0].z
        for i in m.groups[name]: blend(i,name,name+'Shank',.5+(k-m.vertices[i].z)/.066)
        for i in m.groups[name+'Shank']:
            z = m.vertices[i].z
            if z<.070: blend(i,name+'Shank',name+'Hoof',(.068-z)/.03)
            else: blend(i,name+'Shank',name,.5+(z-k)/.066)
    finish_pbr(obj,[paints[tag][1] for tag in m.face_materials])
    if not stag:
        pigment=obj.data.color_attributes['Pigment'].data
        for loop in obj.data.loops:
            if loop.vertex_index<fleece_count:
                shade=max(0.,min(1.,(.54-obj.data.vertices[loop.vertex_index].co.z)/.38))
                col=pigment[loop.index].color[:]
                pigment[loop.index].color=(*(c*(1-d*shade) for c,d in zip(col,(.11,.21,.31))),1)
    animal_motion(rig,stag)
    return rig


def wild_oak_crowns(parts, rng):
    from building_craft import Joinery
    from hero_ecology import limb, oak_lobe
    wood = parts['Trunk_Upper']
    # Separate the old, low spreading limbs from the younger upright leaders.
    for i,(a,reach,base,h) in enumerate(((3.54,.54,.52,.98),(-1.13,.48,.64,1.10),
             (.28,.50,.68,1.28),(2.14,.45,.79,1.33),(.98,.32,.97,1.50),
             (3.54,.28,1.08,1.58),(-.63,.18,1.22,1.70))):
        leaves=parts.setdefault('Canopy_'+str(1+i//2),Joinery())
        f=Vector((cos(a),sin(a),0)); side=Vector((-f.y,f.x,0))
        start=Vector((.008+.045*sin(base*8),.012,base))
        elbow=start+f*reach*.48-side*.052+Vector((0,0,.105))
        end=Vector((reach*f.x,reach*f.y,h))
        fork=elbow.lerp(end,.57)+side*.037
        other=fork+side*(.158*(-1)**i)+Vector((0,0,.105))
        limb(wood,[(*start,.079-i*.005),(*elbow,.061-i*.004),
                   (*fork,.043-i*.002),(*end,.014)],6,'umber')
        limb(wood,[(*elbow,.031),(*fork,.028),(*other,.010)],5,'cork')
        for j,(p,w,d,r) in enumerate(((end,.221,.191,.143),(other,.175,.174,.119),
                                     (end-f*.118+Vector((0,0,.115)),.237,.202,.161))):
            shade=('canopy','fern','lime','sunleaf')[min(3,(i+j)//2)]
            oak_lobe(leaves,rng,p,w,d,r,shade)
            # Pairs of pinched, lobed oak leaves interrupt the scalloped canopy masses.
            for k in range(2):
                b=a+.51*j+(k-.5)*1.40
                lead=Vector((cos(b),sin(b),-.30)); lateral=Vector((-sin(b),cos(b),0))
                origin=p+Vector((.79*w*cos(b),.79*d*sin(b),.016))
                levels=((0,0),(.22,.10),(.44,.23),(.49,.13),(.70,.23),(.77,.10),(1,0))
                mid=origin+lead*.089+Vector((0,0,.018))
                edge=[origin+.15*(lead*t+lateral*v*s) for s in (1,-1)
                      for t,v in (levels if s==1 else reversed(levels[1:-1]))]
                leaves.solid([mid]+edge,[(0,1+n,1+(n+1)%len(edge)) for n in range(len(edge))],
                             [shade if n<6 else 'fern' for n in range(len(edge))])
    # Interior leaf pillows bridge neighbouring forks while leaving open sky over the crook.
    for tier,center,w,d,h,tint in ((1,(-.19,-.06,1.05),.204,.163,.109,'canopy'),
            (2,(.08,.036,1.275),.25,.211,.126,'fern'),
            (3,(-.035,.038,1.49),.246,.207,.141,'lime')):
        oak_lobe(parts['Canopy_'+str(tier)],rng,Vector(center),w,d,h,tint)


def highland_pine_crowns(parts,rng):
    from building_craft import Joinery
    from hero_ecology import pine_fan
    tiers=((.59,.575,.161,7),(.91,.505,.155,7),(1.19,.413,.130,6),
           (1.46,.310,.110,5),(1.67,.201,.088,5))
    for tier,(z,r,w,count) in enumerate(tiers):
        leaves=parts['Canopy_'+str(tier+1)]=Joinery()
        for j in range(count):
            a=tier*2.34+tau*j/count+rng.uniform(-.15,.15)
            f=Vector((cos(a),sin(a),0)); up=Vector((0,0,1))
            p=Vector((-.05+.07*z,.018*sin(5*z),z+rng.uniform(-.039,.039)))
            length=r*rng.uniform(.83,1.10)
            elbow=p+f*length*.40+up*.055
            parts['Trunk_Upper'].stick(p,elbow,.037,'umber',end_width=.015,n=3)
            pine_fan(leaves,p.lerp(elbow,.51),a,length*.88,w,length*(.29-.025*tier),rng)
            if (j+tier)%3==0:
                side=Vector((-f.y,f.x,0))*(-1)**j
                end=elbow+f*length*.41+side*w-up*.061
                mid=elbow.lerp(end,.56)
                leaves.solid([elbow,mid-side*w*.28,mid+up*.024,mid+side*w*.31,end],
                             [(0,2,1),(1,2,4),(0,3,2),(2,3,4)],['fir','pine','pine','tip'])
                if j==0 and tier in (0,3):
                    for offset in (-.030,.028):
                        cone=mid+side*offset-up*.038
                        leaves.rings([[cone+Vector((r*cos(t),r*sin(t),h))
                                      for t in (tau*k/5+phase for k in range(5))]
                                      for r,h,phase in ((.008,-.035,.2),(.019,-.012,.45),
                                                        (.021,.010,0),(.011,.027,.3))],'cork')
        if tier==4:
            for j in range(3):
                pine_fan(leaves,Vector((.075,.008,1.775)),j*tau/3,.096,.040,-.03,rng)


def build_tree(kind):
    from building_craft import Joinery
    from hero_ecology import COLORS, PROFILE, limb
    from random import Random
    oak=kind=='oak_tree'
    parts={'Trunk_Base':Joinery(),'Trunk_Upper':Joinery()}
    base,upper=parts.values()
    path=([(.012,0,.006,.179),(-.034,.018,.17,.146),(-.075,0,.36,.123),
           (-.041,-.013,.51,.117),(.045,.006,.79,.083),(.013,.055,1.05,.062),
           (.064,.050,1.30,.037),(.045,.015,1.68,.012)] if oak else
          [(-.07,0,.006,.115),(-.048,.016,.23,.090),(-.053,.008,.38,.082),
           (-.027,-.009,.64,.071),(.014,.012,.96,.057),(.038,-.010,1.25,.042),
           (.055,.011,1.54,.029),(.078,.008,1.82,.012),(.074,.009,1.92,.004)])
    rings=[[(x+r*(1+.16*cos(5*a+z))*cos(a),y+r*(1+.16*cos(5*a+z))*sin(a),z)
            for a in (tau*i/12+.19*z for i in range(12))] for x,y,z,r in path]
    streak=['fissure','umber','cork','umber','umber','moss']*2
    base.rings(rings[:3],['endgrain']+streak*2+['endgrain'])
    upper.rings(rings[2:],['endgrain']+streak*(len(rings)-3)+['cork'])
    for i in range(7 if oak else 6):
        a=i*2.40
        f=Vector((cos(a),sin(a),0)); side=Vector((-f.y,f.x,0)); root=Vector(path[0][:3])
        route=[root+f*r+side*s+Vector((0,0,z)) for r,s,z in
               ((.035,0,.275),(.124,.024,.115),(.224,-.019,.044),(.324,-.055,.011))]
        limb(base,[(*p,w*(1 if oak else .78)) for p,w in zip(route,(.077,.058,.037,.011))],
             6 if oak else 5,'moss' if oak and i%3==0 else 'umber',a)
    colors=COLORS|({'canopy':'4b7948','fern':'78964a','olive':'777d3d','shadowleaf':'435937',
                     'sunleaf':'b8bd57','lime':'a1ad53'} if oak else
                    {'umber':'82513c','cork':'ac7958','moss':'916047','fir':'315746',
                     'pine':'517963','lightneedle':'7fa083','tip':'a2ac70'})
    (wild_oak_crowns if oak else highland_pine_crowns)(parts,Random(1709 if oak else 1931))
    finish_layers(kind,parts,1.38 if oak else 1.32,colors,PROFILE)


def split_parts(obj, labels):
    """Split the painted mesh without recalculating AO, normals or atlas coordinates."""
    for label in dict.fromkeys(labels):
        data = obj.data.copy()
        bm = bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if labels[f.index] != label], context='FACES')
        bm.to_mesh(data)
        bm.free()
        # GLTFLoader names the children of multi-material meshes after the mesh
        # datablock. Only the parent node should match the client's harvest pattern.
        data.name = label.replace('Ore_Tier_', 'Mineral_Surface_')
        bpy.context.collection.objects.link(bpy.data.objects.new(label, data))
    bpy.data.objects.remove(obj, do_unlink=True)


def finish_layers(kind, parts, span, colors, profiles):
    whole, layer_ids = Joinery(), []
    names = list(parts)
    for i, layer in enumerate(parts.values()):
        offset = len(whole.verts)
        whole.verts.extend(map(Vector, layer.verts))
        whole.faces.extend(tuple(offset+j for j in f) for f in layer.faces)
        whole.materials.extend(layer.materials)
        layer_ids.extend([i]*len(layer.faces))
    lo,hi = [Vector([fn(v[i] for v in whole.verts) for i in range(3)]) for fn in (min,max)]
    origin = Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
    whole.verts = [(v-origin)*(span/max(hi.x-lo.x,hi.y-lo.y)) for v in whole.verts]
    obj = whole.object(kind,palette(colors),ao=True)
    # Face attributes survive the atlas builder's n-gon triangulation.
    def set_face_values(name, values):
        obj.data.attributes.new(name,'INT','FACE').data.foreach_set('value',values)
    set_face_values('harvest_layer',layer_ids)
    surfaces = [profiles[k] for k in whole.materials]
    if kind == 'gold_mine':
        set_face_values('exposed_gold',[int(s=='gold') for s in surfaces])
    finish_pbr(obj,surfaces)
    if kind == 'gold_mine':
        stone = obj.data.materials[0]
        stone.name = 'PBR Veined granite'
        metal = stone.copy()
        metal.name = 'PBR gold ore'
        obj.data.materials.append(metal)
        for face, gold in zip(obj.data.polygons,obj.data.attributes['exposed_gold'].data,strict=True):
            face.material_index = gold.value
        obj.data.attributes.remove(obj.data.attributes['exposed_gold'])
    labels = [names[v.value] for v in obj.data.attributes['harvest_layer'].data]
    obj.data.attributes.remove(obj.data.attributes['harvest_layer'])
    split_parts(obj,labels)


def build_berries():
    from gen_wave4_plants import COLORS, PROFILES, currant_leaf, currant_truss, fruit, sheet
    from hero_ecology import limb
    rng, up, stool = Random(4871), Vector((0,0,1)), Joinery()
    parts = {'Currant_Canes':stool}
    # Four hanging racemes grow on the outside of the bush, where the fruit is visible.
    for i,a in enumerate((-.98,-2.43,.42,2.12,1.46,-.06)):
        f, s = Vector((cos(a),sin(a),0)), Vector((-sin(a),cos(a),0))
        knee = .16*f+.035*s+up*(.22+.015*(i%3))
        fork = (.30+.02*(i%2))*f-.024*s+up*(.47+.061*sin(a*3))
        tip = fork+.09*f+.014*s-up*.018
        limb(stool,[(*(.048*f+up*.008),.033),(*knee,.025),(*fork,.015),(*tip,.006)],5,'cane')
        for k in range(2):
            bud = knee.lerp(fork,.54)+s*(.106 if k else -.079)+up*(.15 if k else .07)
            limb(stool,[(*knee.lerp(fork,.40),.013),(*bud,.004)],4,'spur')
            for j in range(3):
                tint=('lime','blade','fern','hazel')[(i+j+k)%4]
                currant_leaf(stool,bud-up*(.020*j),a+2.1*j+.6*k,.123+rng.random()*.052,
                             rng.uniform(-.24,.7),rng.uniform(-.38,.38),tint,j==0)
        for k in range(3):
            currant_leaf(stool,fork,a+(k-1)*1.13,.164+.025*k,.25-.19*k,.31*cos(a+k),
                         'blade' if k!=1 else 'under',k==0)
        if i>=4:
            continue
        cluster=parts[f'Berry_Cluster_{i+1}']=Joinery()
        currant_truss(cluster,tip,a,5,rng)
        currant_truss(cluster,tip-s*.060+up*.025,a+.74,4,rng)
        limb(cluster,[(*fork,.007),(*(tip-s*.060+up*.025),.004)],3,'petiole')
        for j in range(2):
            center=tip+s*(.018+j*.045)+up*.025
            for k in range(5):
                yaw=.4*j+tau*k/5
                d=Vector((cos(yaw),sin(yaw),.48)); cross=Vector((-d.y,d.x,0))
                sheet(cluster,[center,center+d*.014-cross*.007,center+d*.024,
                               center+d*.014+cross*.007],[(0,1,2,3)],['petal'])
            fruit(cluster,center,.006,.006,4,a,'pollen')
    stool.rings([[(.214*r*cos(j*tau/11),.169*r*sin(j*tau/11),z) for j in range(11)]
                 for z,r in ((0,.84),(.014,1),(.025,.73))],'mould')
    finish_layers('berry_bush',parts,1.14,COLORS|{'petal':'f4e2ca','pollen':'cba449'},
                  PROFILES|{'petal':'leaf','pollen':'leaf'})


def build_mine(kind):
    from gen_wave4_plants import sheet
    from hero_ecology import COLORS, PROFILE, bed, crystal
    from marble_quarry import PIGMENTS, derrick, ledge
    is_gold=kind=='gold_mine'
    prefix='Ore' if is_gold else 'Rock'
    parts={f'{prefix}_Tier_{i}':Joinery() for i in (1,2,3)}
    cap, shelf, base = parts.values()
    rng=Random(4819 if is_gold else 4821)
    colors={k:v[0] for k,v in PIGMENTS.items()}|COLORS
    profiles={k:v[1] for k,v in PIGMENTS.items()}|PROFILE
    colors.update(quartz='dfd8b6',milk='b6b4ab',lichen='9d9e74')
    profiles.update(quartz='marble',milk='marble',lichen='stone')
    if is_gold:
        # Terraced host rock remains closed as the upper quartz/gold seam is removed.
        for g,x,y,z,w,d,h,a in (
                (base,-.12,.05,0,.37,.29,.20,.22),(base,.22,.03,0,.27,.24,.16,1.12),
                (base,-.18,-.19,0,.28,.17,.12,.46),(shelf,-.15,.07,.12,.31,.22,.27,.16),
                (shelf,.19,.054,.109,.24,.19,.26,.39),(cap,-.055,.10,.31,.24,.16,.20,.4)):
            bed(g,rng,x,y,z,w,d,h,7,a)
        for g,x,y,z,h in ((cap,-.17,.008,.399,.294),(cap,.026,.094,.471,.275),
                           (cap,.12,.103,.430,.190),(shelf,-.244,-.032,.253,.175),
                           (shelf,.195,-.048,.277,.208),(shelf,.288,.10,.272,.123)):
            for j in range(6):
                a=.40+2.4*j
                p=Vector((x+.044*cos(a)*(j!=0),y+.045*sin(a)*(j!=0),z-.016*(j%3)))
                first=len(g.materials)
                crystal(g,p,h*(1-.098*j),h*(.17 if j==0 else .143),.24+.115*j,a,5)
                if j in (2,5):
                    g.materials[first:]=['quartz' if tag=='electrum' else 'milk'
                                         for tag in g.materials[first:]]
        for x in (.035,.290):
            base.stick((x,-.268,.015),(x+.016,-.247,.179),.050,'heartwood',n=6)
            base.stick((x-.023,-.249,.165),(x+.056,-.249,.165),.050,'hemp',n=6)
        base.stick((-.002,-.249,.190),(.365,-.249,.169),.056,'cut',n=6)
    else:
        # The pale working face climbs diagonally behind a low, independent timber crane.
        for g,x,y,z,w,d,h,a,c in (
                (base,-.14,.08,0,.65,.46,.21,-.19,'ash'),(base,.235,.07,0,.49,.41,.19,-.26,'crust'),
                (base,.10,-.225,0,.53,.31,.136,-.25,'marble'),(shelf,-.12,.10,.15,.52,.38,.235,-.17,'marble'),
                (shelf,.215,.085,.12,.42,.35,.225,-.22,'ash'),(shelf,.216,-.111,.11,.34,.20,.153,-.19,'marble'),
                (cap,-.106,.112,.315,.402,.315,.255,-.10,'marble'),(cap,.180,.111,.293,.334,.26,.185,-.18,'calcite')):
            ledge(g,rng,x,y,z,w,d,h,a,c)
        crane_start=len(base.verts)
        derrick(base)
        for v in base.verts[crane_start:]:
            v.x=v.x*.83-.049
            v.y=v.y*.91-.072
            v.z*=.67
        for j in range(5):
            x=-.078+j*.056
            base.stick((x,-.295,.129),(x+.008,-.288,.156),.014,'iron',end_width=.022,n=4)
        # Dressed stock, a worn mallet and its timber sleepers sit in front of the face.
        for x in (-.34,-.18):
            base.stick((x,-.365,.016),(x,-.225,.016),.037,'heartwood',n=5)
        base.bevel_box(-.256,-.30,.027,.225,.109,.057,'marble',.008)
        base.bevel_box(-.268,-.286,.084,.185,.087,.046,'calcite',.008)
        base.stick((-.338,-.319,.142),(-.209,-.252,.144),.015,'cut',n=6)
        base.stick((-.228,-.226,.147),(-.196,-.279,.147),.035,'iron',n=6)
    for layer in (cap,shelf):
        # Mineral ribbons follow exposed cleavage faces. Their broad middle splits
        # into a narrow taper where the inclusion disappears into the host rock.
        for face,tag in list(zip(layer.faces,layer.materials)):
            if len(face)!=4 or tag!=('granite' if is_gold else 'marble'):
                continue
            p,q,r,s=(Vector(layer.verts[i]) for i in face)
            normal=(q-p).cross(s-p).normalized()
            if normal.z>.64:
                continue
            offset=normal*.0012
            band=[]
            for u,h,w in ((.03,.43,.018),(.29,.61,.067),(.54,.39,.028),(.81,.49,.054),(.98,.32,.006)):
                bottom,top=p.lerp(q,u),s.lerp(r,u)
                band.extend((bottom.lerp(top,h-w)+offset,bottom.lerp(top,h+w)+offset))
            sheet(layer,band,[(j,j+2,j+3,j+1) for j in (0,2,4,6)],
                  ['milk','honeygold','electrum','milk'] if is_gold else ['ash','calcite','calcite','ash'])
    for j in range(17):
        a=j*2.399+.19
        x,y=(.41+.055*cos(j))*cos(a),(.32+.049*cos(3*j))*sin(a)
        size=.042+.051*rng.random()
        ledge(base,rng,x,y,0,size,size*.71,size*.50,a,
              'weathering' if is_gold else ('calcite','ash','crust')[j%3],chip=True)
    finish_layers(kind,parts,1.16,colors,profiles)


HEROES=('villager','archer','knight')
ANIMALS=('sheep','deer')
TREES=('oak_tree','pine_tree')
ASSETS=HEROES+ANIMALS+TREES+('berry_bush','gold_mine','stone_mine')


def export_asset(root, kind):
    reset_scene()
    flags={'export_tangents':True,'export_vertex_color':'ACTIVE'}
    if kind in HEROES or kind in ANIMALS:
        (build_hero if kind in HEROES else build_animal)(kind)
        flags.update(rigid_parts=kind in HEROES,export_animation_mode='ACTIONS',
                     export_skins=True,export_force_sampling=kind=='archer' or kind in ANIMALS)
    elif kind in TREES:
        build_tree(kind)
    elif kind=='berry_bush':
        build_berries()
    else:
        build_mine(kind)
    folder='units' if kind in HEROES else 'nature'
    export_glb(str(root/folder/(kind+'.glb')),**flags)


if __name__=='__main__':
    directory,only=generator_args()
    for asset in selected_assets(ASSETS,only,key=str):
        export_asset(directory,asset)
