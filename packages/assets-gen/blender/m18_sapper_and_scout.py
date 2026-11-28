"""Seven-head M18 specialists. Front is -Y, boot soles are at Z=0."""
from math import cos, sin, tau, pi
from unittest.mock import patch

import bpy
import numpy as np
from mathutils import Vector
import gen_m15_highcraft_infantry_w2 as infantry
import pbr_craft as pbr
from common_utils import make_pbr_material, export_glb
from hero_figures import OPEN, drape, face
from m15_humanoid_craft import bead, piping, refine, team_surface, garment_uv
from m15_humanoid_motion import smooth_skin, ground_export
from unit_mesh import UnitMesh
from unit_motion import Pose, ground_fall, foot_run, idle, fall


PIGMENTS = infantry.PIGMENTS | {
    'tan': ('skin', (.43,.21,.116)), 'blush': ('skin', (.37,.15,.08)),
    'cheek': ('skin', (.47,.23,.13)), 'lip': ('skin', (.30,.12,.085)),
    'eye': ('skin', (.38,.31,.23)), 'iris': ('hair', (.04,.026,.014)),
    'ebony': ('hair', (.026,.018,.016)), 'beard': ('hair', (.070,.045,.033)),
    'salt': ('hair', (.12,.084,.057)), 'rawhide': ('leather', (.40,.17,.063)),
    'teal': ('silk', (.038,.26,.245)), 'jade': ('silk', (.025,.14,.11)),
    'copper': ('silk', (.58,.19,.047)), 'ivory': ('marble', (.82,.68,.44)),
    'obsidian': ('obsidian', (.085,.095,.11)), 'staves': ('wood', (.56,.34,.17)),
    'endgrain': ('endgrain', (.49,.29,.135)), 'gambeson': ('quilt', (.165,.205,.24)),
    'ivory_cotton': ('quilt', (.76,.62,.42)), 'amber': ('cloth', (.71,.32,.055)),
    'stitched_linen': ('cloth', (.49,.34,.20)),
}
PALMS = {
    'petard': ((-.124,-.130,.544),(.124,-.130,.544)),
    'eagle_scout': ((-.169,-.052,.597),(.150,-.061,.485)),
}


def dress_body(mesh, kind, grips):
    eagle = kind == 'eagle_scout'
    with patch.dict(infantry.GRIPS, {kind:grips}):
        infantry.body(mesh,kind)
    owners = {i:bone for bone,indices in mesh.groups.items() for i in indices}
    if eagle:
        # Cut away the last and ankle leather of the common boot for the open sandal.
        keep=[i for i,p in enumerate(mesh.faces) if not (
            owners[p[0]].startswith('Shin.') and max(mesh.vertices[v].z for v in p)<.079)]
        mesh.faces=[mesh.faces[i] for i in keep]
        mesh.face_materials=[mesh.face_materials[i] for i in keep]
    for index,poly in enumerate(mesh.faces):
        owner = owners[poly[0]]
        z = sum(mesh.vertices[i].z for i in poly)/len(poly)
        tag = mesh.face_materials[index]
        if owner == 'Head':
            tag = 'tan'
        elif owner == 'Chest':
            tag = 'ivory_cotton' if eagle else 'gambeson'
            if z>.815: tag = 'tan'
        elif owner.startswith(('Fore.', 'Arm.', 'Hand.')):
            if eagle: tag = 'tan' if not owner.startswith('Fore.') or tag!='leather' else 'rawhide'
            elif owner.startswith('Arm.'): tag='gambeson'
            else: tag = 'tan' if owner.startswith('Fore.') and z>.60 else 'ochre'
        elif eagle and owner.startswith(('Shin.','Thigh.')):
            tag = 'tan' if z>.023 else 'darkleather'
        mesh.face_materials[index]=tag
    h=mesh.brush('Head')
    start=len(mesh.vertices)
    face(h,not eagle)
    # Transfer sculpted brow, lids, nose and cheek planes into the M15 cranial envelope.
    for v in mesh.vertices[start:]:
        v.x*=.59
        v.y=.61*v.y-.004
        v.z=.841+(v.z-.528)*.804
    if not eagle:
        for s in (-1,1):
            drape(h,[[(s*.042,-.032,.876),(s*.033,-.046,.864),(s*.015,-.059,.862)],
                     [(s*.035,-.031,.851),(s*.021,-.047,.844),(0,-.051,.840)]],'beard')
    for tag,(surface,rgb) in PIGMENTS.items():
        sampler=pbr.SURFACES[surface]
        mesh.palette[tag]=make_pbr_material('M18 '+tag,(*rgb,1),sampler[2],sampler[3])


def band(brush,z,w,d,height,tag,sides=24):
    brush.loft([(0,.003,z,w,d),(0,.003,z+height*.23,w+.002,d+.002),
                (0,.003,z+height*.80,w+.002,d+.002),(0,.003,z+height,w,d)],tag,sides,OPEN)


def apron(mesh):
    b=mesh.brush('Chest')
    # A seamless wool collar sits over the jacket. The open lower rim rolls down at the nape.
    rings=[]
    for width,depth,z in ((.047,.044,.823),(.065,.053,.814),(.106,.068,.801),(.137,.069,.778)):
        rings.append([(width*cos(a),.002+depth*sin(a),z-.018*max(0,sin(a)))
                      for a in (j*tau/28 for j in range(28))])
    b.sections(rings,'team',OPEN)
    piping(b,rings[-1]+[rings[-1][0]],.0026,'navy',7)
    for s in (-1,1):
        panel=[]
        for z,w,d,split in ((.785,.076,.057,0),(.735,.092,.070,0),
                            (.630,.081,.065,0),(.538,.089,.064,0),
                            (.464,.096,.066,0),(.400,.109,.072,.003),(.315,.123,.081,.009)):
            panel.append([(s*(split+(w-split)*j/8),-d+.021*(j/8)**2+.003*cos(j*1.8),
                           z+(.008*(j/8)**2 if z<.4 else 0)) for j in range(9)])
        drape(b,panel,'rawhide')
        piping(b, [row[-1] for row in panel], .0024,'darkleather',6)
        piping(b,panel[-1],.0026,'ochre',6)
        for row in (panel[0],panel[-1]):
            x,y,z=row[-2]
            b.jewel((x,y-.002,z+.004),(.005,.003,.005),'brass')
        # The two folds of the blue shoulder stole pass over the collar and down the back.
        drape(b,[[(s*(.048+j*.012),y,z-.002*abs(j-1)) for j in range(4)]
                 for y,z in ((-.072,.726),(-.065,.765),(-.039,.798),(.003,.813),(.048,.791),(.066,.735))],'team')
        for j in range(4):
            x=s*(.025+.017*j)
            piping(b,[(x,.058-.016*(j/4)**2,z) for z in (.468,.52,.60,.69,.735)],.0015,'gambeson',5)
        b.loft([(s*.097,.007,.423,.018,.026),(s*.103,.001,.444,.029,.034),
                (s*.103,.001,.481,.030,.032),(s*.10,.001,.498,.024,.026)],'darkleather',12)
        b.jewel((s*.113,-.028,.47),(.008,.004,.009),'brass')
        side='L' if s>0 else 'R'
        shoulder=mesh.bones['Arm.'+side][0]
        elbow=mesh.bones['Fore.'+side][0]
        infantry.limb_contour(mesh.brush('Arm.'+side),shoulder,elbow,
                              [(.75,.036,.038),(.78,.038,.039),(.85,.036,.038),(.87,.034,.036)],'linen',16)
    band(b,.499,.094,.065,.022,'darkleather')
    piping(b,[(-.014,-.068,.501),(-.014,-.068,.522),(.014,-.068,.522),
              (.014,-.068,.501),(-.014,-.068,.501)],.0028,'brass',7)


def iron_hat(mesh):
    h=mesh.brush('Head')
    rings=[]
    for w,d,z in ((.061,.068,.941),(.080,.089,.922),(.083,.091,.927),(.063,.070,.950),
                  (.056,.062,.965),(.048,.053,.981),(.035,.040,.994),(.018,.021,1.002),(.006,.009,1.004)):
        rings.append([(w*cos(a),.004+d*sin(a),z+.004*cos(2*a)) for a in (j*tau/32 for j in range(32))])
    h.sections(rings[:2],'darkleather',OPEN)
    h.sections(rings[1:3],'steel',OPEN)
    h.sections(rings[2:],'iron',(False,True))
    for j in range(12):
        a=j*tau/12
        h.jewel((.061*cos(a),.004+.067*sin(a),.954),(.0027,.0027,.003),'brass')


def coopered_keg(mesh):
    # Separate convex staves and inset timber heads keep the end grain and the hoops distinct.
    mesh.bone('Weapon',(0,-.122,.59),'Chest')
    b=mesh.brush('Weapon')
    yc,zc=-.121,.599
    levels=((-.119,.064),(-.104,.074),(-.070,.081),(-.026,.085),
            (.026,.085),(.070,.081),(.104,.074),(.119,.064))
    def point(x,r,a):
        return x,yc+r*cos(a),zc+r*sin(a)
    for j in range(18):
        a0,a1=(j+.025)*tau/18,(j+.975)*tau/18
        rows=[[point(x,r,a0),point(x,r+.0003,(a0+a1)/2),point(x,r,a1)] for x,r in levels]
        drape(b,rows,'staves' if j%4 else 'wood')
    def ring(x,r):
        return [point(x,r,j*tau/36) for j in range(36)]
    for s in (-1,1):
        xs=s*.118
        b.sections([ring(xs,.064),ring(xs+s*.001,.059),ring(xs-s*.002,.057)],
                   'wood',(False,False))
        b.sections([ring(xs-s*.002,.057),ring(xs-s*.0021,.055)],'endgrain',(False,True))
        b.sections([ring(s*.075,.0805),ring(s*.077,.0825),
                    ring(s*.091,.0798),ring(s*.093,.077)],'iron',OPEN)
        for y in (-.019,.018):
            extent=(.055**2-y**2)**.5
            piping(b,[(xs-s*.0014,yc+y,zc-extent),(xs-s*.0014,yc+y,zc+extent)],.0009,'wood',5)
        for a in (1.3,2.8,4.3,5.7):
            b.jewel(point(s*.084,.0815,a),(.003,.0028,.003),'steel')


def pennon(b,root,tip,width,tag,end):
    """A feather with a bowed shaft, paired vanes, a cut tip and a raised central rib."""
    root,tip=Vector(root),Vector(tip)
    length=tip-root
    side=length.cross(Vector((0,-1,.10)))
    if side.length<.001: side=Vector((1,0,0))
    side.normalize()
    rows=[]
    for t,w in ((0,.08),(.18,.58),(.43,1),(.64,.92),(.78,.73),(.90,.42),(1,.015)):
        q=root+length*t+Vector((0,-.012*sin(pi*t),.010*sin(pi*t)))
        offset=side*w*width
        rows.append([q-offset,q+Vector((0,-.0028,0)),q+offset])
    drape(b,rows[:5],tag)
    drape(b,rows[4:],end)
    piping(b,[r[1] for r in rows[:-1]],width*.085,'ochre',5)


def eagle_regalia(mesh):
    h=mesh.brush('Head')
    # Dark hair behind the temples leaves the cheek and jaw visible under the beak.
    drape(h,[[(w*sin(a),cy+d*cos(a),z-.012*abs(sin(a)))
              for a in (-1.72+j*.215 for j in range(17))]
             for z,w,cy,d in ((.963,.052,.012,.052),(.929,.058,.012,.052),
                               (.894,.054,.014,.050),(.854,.049,.017,.045),(.826,.041,.018,.038))],'ebony')
    h.loft([(0,.006,.927,.058,.062),(0,.006,.950,.061,.067),(0,.008,.974,.054,.061),
            (0,.015,.990,.036,.044),(0,.020,.997,.016,.022)],'rawhide',24)
    # Ochre orbital ridges flank the hooked ivory beak; both reliefs belong to the headdress.
    for s in (-1,1):
        bead(h,(s*.038,-.047,.960),(.021,.014,.013),'ochre',12)
        bead(h,(s*.040,-.060,.958),(.008,.004,.007),'obsidian',10)
        piping(h,[(s*.010,-.058,.964),(s*.031,-.060,.972),
                  (s*.052,-.046,.964),(s*.059,-.026,.947)],.005,'brass',8)
        bead(h,(s*.060,.002,.919),(.010,.022,.023),'brass',12)
        bead(h,(s*.067,-.001,.919),(.007,.013,.014),'teal',10)
        for j in range(3):
            pennon(h,(s*.056,.002+j*.013,.932),(s*.060,.013+j*.017,.876+.005*j),
                   .008,'ochre','copper')
    rings=[]
    for y,z,w,ht in ((-.055,.951,.029,.022),(-.068,.949,.025,.020),
                      (-.083,.945,.018,.016),(-.094,.937,.011,.012),
                      (-.098,.928,.006,.008),(-.096,.921,.002,.003)):
        rings.append([(w*cos(j*tau/12),y,z+ht*sin(j*tau/12)) for j in range(12)])
    h.sections(rings,'ivory')
    for s in (-1,1):
        for i in range(8):
            t=i/7
            pennon(h,(s*(.016+.032*t),.016+.018*t,.986-.050*t),
                   (s*(.040+.079*t),.113+.047*sin(t*pi)+.021*t,1.063-.19*t),
                   .018 if i in (0,7) else .023,'jade' if i%2 else 'teal','copper')
    b=mesh.brush('Chest')
    # Diamond-quilted cotton vest fitted directly to the nine torso sections.
    bust=((.496,.092,.064),(.547,.083,.057),(.612,.086,.056),(.673,.103,.066),
          (.721,.114,.067),(.752,.115,.066),(.779,.116,.061),(.792,.114,.057),
          (.808,.068,.046))
    def vest_point(z,a):
        for (za,wa,da),(zb,wb,db) in zip(bust,bust[1:]):
            if z<=zb:
                t=max(0,(z-za)/(zb-za))
                return ((wa+(wb-wa)*t)*sin(a),.002-(da+(db-da)*t)*cos(a),z)
        return .068*sin(a),.002-.046*cos(a),z
    rings=[[vest_point(z,j*tau/24) for j in range(24)] for z,w,d in bust]
    b.sections(rings,'ivory_cotton',OPEN)
    for z in (.50,.798):
        piping(b,[vest_point(z,j*tau/32) for j in range(33)],.0028,'ochre',6)
    for side in (-1,1):
        for j in range(7):
            path=[]
            for k in range(12):
                a=j*tau/7+side*.245*k
                x,y,z=vest_point(.502+.291*k/11,a)
                path.append((x+.004*sin(a),y-.004*cos(a),z))
            piping(b,path,.0024,'stitched_linen',4)
    for j in range(12):
        a=(j+.5)*tau/12
        rows=[]
        for z,w,d in ((.516,.090,.062),(.455,.097,.070),(.384,.111,.071),(.316,.119,.078)):
            rows.append([(w*sin(t),.002-d*cos(t),z+(.009*cos(j*1.8) if z<.32 else 0))
                         for t in (a+(k/4-.5)*.495 for k in range(5))])
        drape(b,rows,'amber' if j%2 else 'copper')
        piping(b,rows[-1],.0027,'linen',6)
    band(b,.478,.092,.067,.036,'team')
    drape(b,[[(-.020,-.068,z),(-.003,-.073,z-.004),(.013,-.069,z)]
             for z in (.507,.468,.430,.391)],'team')
    # Calf lacing follows each tapered shin and is carried by that shin's animation.
    for side,s in (('L',1),('R',-1)):
        wrist=mesh.bones['Hand.'+side][0]
        elbow=mesh.bones['Fore.'+side][0]
        infantry.limb_contour(mesh.brush('Fore.'+side),elbow,wrist,
                              [(.55,.034,.034),(.60,.036,.035),(.85,.028,.029),
                               (.99,.025,.026)],'rawhide',12)
        infantry.limb_contour(mesh.brush('Fore.'+side),elbow,wrist,
                              [(.62,.036,.035),(.67,.035,.035)],'brass',12)
        shin=mesh.brush('Shin.'+side)
        xx,yy=s*.078,.006+s*.022
        # Welt, fleshy instep, sloping toe box and open straps are separate silhouettes.
        last=[(-.020,.032),(.020,.032),(.025,.010),(.025,-.038),(.032,-.067),
              (.024,-.090),(.007,-.100),(-.014,-.097),(-.027,-.085),(-.027,-.066),(-.021,-.037)]
        def foot_ring(z,w,l):
            return [(xx+s*(x*w-.09*y),yy+y*l,z+.003*max(0,-y/.10)) for x,y in last]
        shin.sections([foot_ring(0,1,1),foot_ring(.008,1.04,1),foot_ring(.014,1,1)],'darkleather')
        shin.sections([foot_ring(.014,.90,.93),foot_ring(.026,.90,.87),
                       foot_ring(.043,.75,.65),foot_ring(.062,.65,.29)],'tan')
        for y,z,half in ((-.067,.045,.027),(-.028,.062,.026)):
            drape(shin,[[(xx+s*(t*half-.09*y),yy+y+dy,z-.030*t*t)
                         for t in (-1,-.65,0,.65,1)] for dy in (-.006,.006)],'darkleather')
        knee=mesh.bones['Shin.'+side][0]
        ankle=Vector((xx,yy,.055))
        infantry.limb_contour(shin,knee,ankle,[(.37,.041,.043),(.42,.041,.042)],
                              'darkleather',16)
        for sign in (-1,1):
            points=[]
            for j in range(20):
                t=j/19
                a=sign*t*tau*1.18
                z=.044+.137*t
                center=ankle.lerp(knee,(z-ankle.z)/(knee.z-ankle.z))
                r=.023+.016*t*t
                points.append((center.x+r*sin(a),center.y-(r+.003)*cos(a),z))
            piping(shin,points,.0036,'darkleather',5)


def sun_shield(mesh,grip):
    b=mesh.brush('Hand.L')
    x,y,z=grip
    def ring(r,depth):
        return [(x+r*cos(a),y-.034-depth+.14*r*cos(a),z+r*sin(a)) for a in (tau*j/32 for j in range(32))]
    b.sections([ring(.108,-.009),ring(.110,0),ring(.107,.006),ring(.098,.009)],'brass',(True,False))
    b.sections([ring(.098,.009),ring(.066,.017),ring(.028,.023)],'teal',OPEN)
    b.sections([ring(.028,.023),ring(.025,.029),ring(.015,.034),ring(.005,.036)],'brass',(False,True))
    for i in range(10):
        a=tau*i/10
        # The sun rays sit above even the central end of the domed face.
        def sun(d,r,depth):
            return (x+r*cos(a+d),y-.034+.14*r*cos(a+d)-depth,z+r*sin(a+d))
        pts=[sun(0,.026,.035),sun(-.135,.050,.033),sun(.025,.094,.021),
             sun(.135,.050,.033),sun(0,.055,.039)]
        b.solid(pts,[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],'gold')
    for i in range(6):
        t=(i-2.5)/2.5
        p=(x+.083*t,y-.025,z-.104+.034*t*t)
        pennon(b,p,(p[0]+.011*t,p[1]+.004,p[2]-.07+.018*t*t),.009,
               'teal' if i%2 else 'amber','copper')


def ceremonial_spear(mesh,grip):
    b=mesh.brush('Hand.R')
    x,y,_=grip
    b.rod((x,y,.044),(x,y,.990),.0054,.0047,'wood',12)
    for i in range(5):
        b.rod((x,y,.965+.005*i),(x,y,.969+.005*i),.0074,.0070,'brass',12)
    rings=[]
    for z,w,d in ((.987,.004,.005),(.999,.012,.007),(1.021,.017,.006),
                  (1.04,.012,.005),(1.061,.004,.003),(1.073,.0007,.0007)):
        rings.append([(x+w*cos(j*tau/6),y+d*sin(j*tau/6),z) for j in range(6)])
    b.sections(rings,'obsidian')
    for i in (-1,0,1):
        pennon(b,(x,y,.965),(x+i*.014,y+.011,.912+.008*abs(i)),.005,'amber','copper')


def scout_swatch(original,surface,size):
    albedo,normal,orm=original(surface,size)
    if surface=='skin':
        albedo=.85+.22*(albedo-.85)
        normal=.12*normal+np.array((.44,.44,.88))
        orm=.2*orm+np.array((.79,.52,0))
    return albedo,normal,orm


def animate(rig,kind):
    p=Pose(rig)
    bpy.context.scene.render.fps=24
    rig.animation_data_create()
    for clip in ('idle','walk','attack','death'):
        p.begin(clip)
        if clip=='idle': idle(p,kind,False)
        elif clip=='walk': foot_run(p,'skirmisher' if kind=='eagle_scout' else kind)
        elif clip=='death': fall(p,False)
        elif kind=='petard':
            for f,load,push in ((1,0,0),(8,.5,0),(15,1,0),(18,.22,1),(22,0,.90),(27,0,.35),(35,0,0)):
                p.turn('Chest',f,26*load-18*push)
                p.turn('Head',f,-12*load+10*push)
                p.turn('Thigh.R',f,-19*load+8*push)
                p.turn('Shin.R',f,28*load)
                p.turn('Thigh.L',f,-11*load-6*push)
                p.turn('Shin.L',f,16*load)
                p.move('Root',f,0,-.055*push,-.008*load)
        else:
            for f,draw,thrust in ((1,0,0),(8,.55,0),(13,1,.1),(17,.08,1),(21,.15,.8),(30,0,0)):
                p.turn('Chest',f,8*thrust,0,-15*draw+17*thrust)
                p.turn('Head',f,-4*thrust,0,9*draw-9*thrust)
                p.turn('Arm.R',f,-48*draw+18*thrust,-9*draw,9*thrust)
                p.turn('Fore.R',f,-25*draw-48*thrust)
                p.turn('Arm.L',f,-16*draw+10*thrust)
                p.move('Root',f,0,-.040*thrust,0)
        p.ease()
        if clip=='death': ground_fall(rig,34)
    p.clear()
    bpy.context.scene.frame_set(1)


def export_specialist(directory,kind):
    mesh=UnitMesh(kind)
    grips=dict(zip(('R','L'),map(Vector,PALMS[kind])))
    dress_body(mesh,kind,grips)
    if kind=='petard':
        apron(mesh)
        iron_hat(mesh)
        coopered_keg(mesh)
    else:
        eagle_regalia(mesh)
        sun_shield(mesh,grips['L'])
        ceremonial_spear(mesh,grips['R'])
    rig=mesh.assemble()
    obj=rig.children[0]
    profiles=refine(obj,['team' if tag=='team' else PIGMENTS[tag][0] for tag in mesh.face_materials])
    swatch=pbr.swatch
    sample=(lambda surface,size:scout_swatch(swatch,surface,size)) if kind=='eagle_scout' else swatch
    with patch.object(pbr,'face_uv',garment_uv),patch.object(pbr,'swatch',sample):
        pbr.finish_pbr(obj,profiles,texture_size=1024)
    team_surface(obj,profiles)
    root=rig.data.bones['Root'].head_local
    rig['m15_chin']=tuple(root+Vector((0,-.026,.840)))
    rig['m15_crown']=tuple(root+Vector((0,.004,.980)))
    smooth_skin(rig,kind,{side:root+point for side,point in grips.items()},Vector())
    animate(rig,kind)
    obj.data.calc_loop_triangles()
    triangles=len(obj.data.loop_triangles)
    if not 9500 <= triangles <= 14500:
        raise ValueError(f'{kind}: {triangles} triangles outside infantry budget')
    path=directory/(kind+'.glb')
    export_glb(str(path),export_tangents=True,export_vertex_color='ACTIVE',export_skins=True,
               export_animation_mode='ACTIONS',export_force_sampling=True)
    ground_export(path,kind)
    print(f'[M18] {kind}: {triangles} triangles, {path.stat().st_size} bytes',flush=True)
