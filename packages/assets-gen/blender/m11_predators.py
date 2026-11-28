"""Continuous shoulder-to-snout sculpts, painted coats and weighted quadruped anatomy."""

from math import cos, sin, tau

import bpy
from mathutils import Vector

from common_utils import make_pbr_material
from gen_wave4_animals import AnimalMesh, tube
from pbr_craft import finish_pbr
from m11_predator_motion import animate
from m18_w2_frontier_wildlife_predator_sculpt import brows_and_ears, fur_contours, sculpt_hide, sculpt_leg
from m18_w2_frontier_wildlife_predator_coat import apply_coat, map_coat


# y, half-breadth, belly, middle, dorsal crest. A single hide runs over the neck and brow.
BODY = {
    'wild_boar': [
        (.45,.032,.31,.37,.43),(.40,.135,.23,.37,.52),(.30,.186,.20,.38,.56),
        (.15,.206,.19,.39,.58),(-.02,.220,.17,.40,.65),(-.16,.222,.18,.40,.69),
        (-.29,.190,.21,.41,.65),(-.37,.151,.245,.41,.56),(-.46,.129,.262,.391,.510),
        (-.53,.102,.257,.361,.448),(-.62,.079,.245,.325,.391),(-.704,.058,.255,.306,.349)],
    'gray_wolf': [
        (.434,.033,.36,.44,.515),(.38,.119,.30,.455,.56),(.28,.153,.285,.47,.595),
        (.14,.131,.33,.477,.601),(.02,.137,.31,.48,.614),(-.135,.163,.26,.473,.644),
        (-.23,.162,.24,.466,.655),(-.32,.146,.30,.47,.634),(-.405,.120,.376,.484,.610),
        (-.47,.111,.398,.49,.595),(-.529,.090,.394,.477,.54),(-.60,.057,.395,.447,.497),
        (-.682,.039,.397,.427,.455)],
    'brown_bear': [
        (.475,.043,.27,.41,.545),(.427,.177,.18,.42,.59),(.335,.226,.164,.43,.625),
        (.205,.24,.164,.438,.633),(.083,.232,.174,.461,.657),(-.032,.244,.166,.48,.735),
        (-.15,.250,.162,.486,.770),(-.255,.230,.18,.482,.72),(-.344,.20,.252,.496,.658),
        (-.435,.164,.334,.517,.650),(-.51,.144,.351,.510,.617),
        (-.576,.115,.346,.475,.556),(-.642,.091,.356,.442,.508),(-.705,.065,.367,.424,.46)],
    'desert_lion': [
        (.45,.054,.34,.445,.525),(.39,.148,.264,.45,.595),(.277,.165,.27,.461,.605),
        (.12,.140,.310,.474,.595),(-.005,.150,.284,.474,.607),(-.133,.169,.240,.47,.619),
        (-.229,.174,.248,.487,.648),(-.307,.152,.348,.546,.686),
        (-.403,.145,.419,.58,.714),(-.496,.127,.438,.594,.716),
        (-.551,.112,.433,.555,.649),(-.606,.084,.46,.546,.602),(-.648,.06,.478,.533,.560)],
}

# Pelage tones are authored in display space, from sunlit saddle down to legs and lip.
COATS = {
    'wild_boar': ('82604a','583f37','a68260','674d42','b78870'),
    'gray_wolf': ('a69f91','686764','dfd3b9','b1a697','e9dcc4'),
    'brown_bear': ('946642','674637','b48658','805840','bd936d'),
    'desert_lion': ('c39756','a87a45','e1bb76','bf955d','ecd6a2'),
}
DETAIL = {'mane':'664a37','mane_gold':'97704a','mane_dark':'513a31','ivory':'ead2a3',
          'nose':'3e3433','mouth':'493432','ear_in':'ac8371','pupil':'25282a',
          'iris':'966c36','light':'f8ead4','hoof':'50413a','sole':'786451'}
SIZE = {'wild_boar':1.12,'gray_wolf':1.25,'brown_bear':1.52,'desert_lion':1.44}
# Historical local X of the root in the original centered bind pose, in metres.
# The silhouette can grow a differently sized ruff without shifting existing clips.
BIND_X = {'wild_boar':.0018925741314888, 'gray_wolf':0., 'brown_bear':.0038273781538009644,
          'desert_lion':-.00005153566598892212}


def pigment(mesh,kind):
    colors = {**DETAIL, **dict(zip(('coat','saddle','sun','leg','muzzle'),COATS[kind]))}
    for name,code in colors.items():
        rgb=[int(code[i:i+2],16)/255 for i in (0,2,4)]
        linear=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in rgb]
        mesh.palette[name]=make_pbr_material('MAT_PELT_'+name,(*linear,1))


def blob(brush,center,radii,color,sides=8):
    x,y,z=center
    a,b,c=radii
    brush.loft([(x,y,z+c*h,a*r,b*r) for h,r in
                ((-.99,.12),(-.63,.77),(0,1),(.63,.77),(.99,.12))],color,sides)


def profile(stations,y):
    for i in range(1,len(stations)):
        if y >= stations[i][0] or i==len(stations)-1:
            a,b=stations[i-1],stations[i]
            t=min(1,max(0,(a[0]-y)/(a[0]-b[0])))
            return [v+(w-v)*t for v,w in zip(a[1:],b[1:])]


def muzzle(mesh,kind):
    b=mesh.brush('Head')
    y,w,low,z,high=BODY[kind][-1]
    boar=kind=='wild_boar'
    # The boar's flat, warm disc has two raised nostril rims. Cats have paired whisker pads.
    if boar:
        b.sections([[(r*cos(a),y+d,z+h*sin(a)) for a in (i*tau/12 for i in range(12))]
                    for d,r,h in ((.035,w*.91,.036),(.003,w*1.13,.045),(-.014,w*1.10,.041))],'ear_in')
        for s in (-1,1):
            blob(b,(s*.027,y-.015,z+.004),(.012,.003,.016),'nose',8)
            tube(b,[(s*.078,-.555,.294,.031,.028),(s*.107,-.577,.290,.027,.025),
                    (s*.137,-.596,.313,.022,.025),(s*.157,-.588,.352,.017,.016),
                    (s*.161,-.577,.393,.009,.008),(s*.156,-.565,.414,.001,.001)],'ivory',8)
    else:
        cat=kind=='desert_lion'
        if cat:
            for s in (-1,1):
                blob(b,(s*.038,y+.018,z-.012),(.048,.049,.030),'muzzle',8)
                for k in range(3):
                    b.jewel((s*(.05+.008*k),y-.018+.013*k,z-.010),(.003,.003,.003),'saddle')
        b.sections([[(r*cos(a)*(1+.23*sin(a)),y+d,z+h*sin(a)) for a in (i*tau/10 for i in range(10))]
                    for d,r,h in ((.021,w*.77,.023),(-.004,w*.89,.027),(-.019,w*.64,.019))],'nose')
    jaw=mesh.brush('Jaw')
    btm=low+.012
    tube(jaw,[(0,y+.18,btm+.014,w*1.02,.047),(0,y+.095,btm,w*.93,.037),
              (0,y+.040,btm+.005,w*.85,.027),(0,y+.007,btm+.016,w*.57,.013)],
         'leg' if boar else 'muzzle',10)
    if not boar:
        for s in (-1,1):
            tube(b,[(s*w*.75,y+.055,btm+.023,.006,.008),
                    (s*w*.77,y+.050,btm-.003,.001,.001)],'ivory',5)


def tail(mesh,kind):
    paths={
        'wild_boar':[(0,.39,.447,.032),(.012,.46,.438,.021),(.018,.51,.395,.015),(.027,.54,.36,.019),(.03,.57,.339,.002)],
        'gray_wolf':[(0,.353,.471,.061),(.004,.454,.407,.075),(.02,.551,.334,.078),
                     (.052,.646,.231,.067),(.076,.731,.161,.042),(.084,.761,.135,.004)],
        'brown_bear':[(0,.414,.405,.051),(.012,.484,.411,.035),(.020,.516,.384,.008)],
        'desert_lion':[(0,.39,.469,.035),(.009,.490,.434,.025),(.022,.559,.334,.021),
                       (.040,.649,.233,.018),(.084,.731,.181,.017),(.134,.785,.167,.030),
                       (.151,.817,.139,.043),(.163,.858,.100,.028),(.15,.879,.064,.002)]}
    points=paths[kind]
    mesh.bone('Tail',points[0][:3],'Spine')
    mid=len(points)//2
    mesh.bone('TailTip',points[mid][:3],'Tail')
    for name,part in (('Tail',points[:mid+1]),('TailTip',points[mid:])):
        tube(mesh.brush(name),[(x,y,z,r,r*1.12) for x,y,z,r in part],
             'mane_dark' if kind=='desert_lion' and name=='TailTip' else 'saddle',8)


def build_predator(kind):
    mesh=AnimalMesh(kind)
    pigment(mesh,kind)
    mesh.bone('Root',(0,0,.27))
    mesh.bone('Spine',(0,.16,.43),'Root')
    mesh.bone('Neck',(0,-.19,.47),'Spine')
    mesh.bone('Head',(0,-.405,.50),'Neck')
    y,w,low,z,high=BODY[kind][-1]
    mesh.bone('Jaw',(0,y+.177,low+.044),'Head')
    weights={}
    stations=BODY[kind]
    body_chart={}
    sculpt_hide(mesh,kind,stations,weights,body_chart)
    brows_and_ears(mesh,kind,stations,profile)
    muzzle(mesh,kind)
    mane_start=len(mesh.vertices)
    fur_contours(mesh,kind,stations)
    mane_end=len(mesh.vertices)
    tail(mesh,kind)
    tail_end=len(mesh.vertices)
    for s in (-1,1):
        for fore in (True,False):
            sculpt_leg(mesh,kind,s,fore,weights)
    chart=map_coat(mesh,kind,body_chart,(mane_start,mane_end),(mane_end,tail_end))
    # The wolf carries its mask well above the withers, the lion slightly higher
    # at the brow. Retain the original joint pivots and action sample lengths.
    lift={'gray_wolf':.073,'desert_lion':.035}.get(kind,0)
    if lift:
        for p in mesh.vertices:
            t=max(0,min(1,(-p.y-.22)/.25))
            p.z+=lift*t*t*(3-2*t)
    length=max(v.y for v in mesh.vertices)-min(v.y for v in mesh.vertices)
    scale=SIZE[kind]/length
    for p in mesh.vertices: p*=scale
    for p,_ in mesh.bones.values(): p*=scale
    rig=mesh.assemble()
    bpy.ops.object.mode_set(mode='EDIT')
    for name,(pivot,_) in mesh.bones.items():
        bone=rig.data.edit_bones[name]
        bone.head.x=pivot.x+BIND_X[kind]
        bone.tail.x=bone.head.x
    bpy.ops.object.mode_set(mode='OBJECT')
    obj=rig.children[0]
    groups=obj.vertex_groups
    for name in mesh.bones:
        if groups.get(name) is None: groups.new(name=name)
    for i,(a,b,w) in weights.items():
        for entry in list(obj.data.vertices[i].groups): groups[entry.group].remove([i])
        if w<1: groups[a].add([i],1-w,'REPLACE')
        if w>0: groups[b].add([i],w,'REPLACE')
    profiles={'nose':'skin','mouth':'skin','ear_in':'skin','ivory':'leather',
              'pupil':'berry_skin','iris':'berry_skin','light':'berry_skin','hoof':'leather'}
    profiles['study']='study'
    finish_pbr(obj,[profiles.get(t,'hair' if t.startswith('mane') else 'fur') for t in mesh.face_materials],
               emissive_materials={'study':mesh.palette['study']},texture_size=1024)
    apply_coat(obj,kind,chart,stations)
    animate(rig,kind,scale)
