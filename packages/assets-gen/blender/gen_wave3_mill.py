"""Stone grist mill with an oak cap, a sack hoist and four animated linen sails."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, doorway, palette, plot, window
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, place, remove_buried_faces, royal_palette, spun


CY = .14
AXLE = (0, -.56, 1.20)
SHAKES = {'heartwood':'906d4f', 'split_oak':'a5805c', 'weathered':'998368'}


def polar(r, a, z):
    return (r*cos(a), CY+r*sin(a), z)


def cladding(g, a, b, levels, tone):
    """One dressed block, stave or shake with a raised crown and recessed joints."""
    loops = []
    for z, radius, thickness, bevel in levels:
        inset = min((b-a)*.12, .006/radius)
        start, end = a+inset*bevel, b-inset*bevel
        mid = (start+end)/2
        loops.append([polar(rad, theta, z) for theta, rad in (
            (start, radius-thickness), (start, radius-.006), (start+inset, radius),
            (mid, radius+.002), (end-inset, radius), (end, radius-.006),
            (end, radius-thickness), (mid, radius-thickness))])
    g.rings(loops, tone)


def mill_tower(g):
    spun(g,0,CY,[(.076,.516),(.18,.514),(.77,.420)],40,['mortar','mortar'])
    for course in range(10):
        z=.084+course*.067
        n=22+(course%3)
        for i in range(n):
            a=(i+(course%2)*.51)*tau/n
            b=a+tau/n
            r=.542-.106*(z-.08)/.68+.005*sin(i*5.4+course)
            tone=('ashlar','stone','mossstone','creamstone','ashlar','stone')[(i*7+course*5)%6]
            cladding(g,a+.004,b-.004,[(z,r-.008,.036,1),(z+.009,r,.042,0),
                       (z+.049,r-.003,.041,0),(z+.063,r-.010,.035,1)],tone)
    for i in range(7):
        a=(i+.02)*tau/7
        if sin(a)<-.8:
            continue
        foot=Joinery()
        for j in range(5):
            foot.bevel_box(0,-.492+j*.010,.087+j*.095,.15-j*.009,.19-j*.018,.094,
                           ('ashlar','mossstone','stone')[j%3],.011)
        place(g,foot,0,CY,yaw=a+pi/2)
    spun(g,0,CY,[(.735,.427),(.768,.461),(.806,.462),(.832,.426),
                 (1.39,.353),(1.421,.398)],32,['oak','wood','oak','dark','wood'])
    for i in range(38):
        a=i*tau/38
        cladding(g,a+.003,a+tau/38-.003,
                 [(.81,.446,.035,1),(.827,.447,.036,0),(1.374,.373,.029,0),
                  (1.39,.368,.028,1)],('wood','oak','wood','sap','oak')[i%5])
    for z,r in ((.843,.447),(1.205,.398),(1.365,.380)):
        spun(g,0,CY,[(z,r),(z+.005,r+.007),(z+.025,r+.007),(z+.032,r)],
             38,['iron','iron','bronze'])
        for i in range(19):
            a=i*tau/19+.03
            g.stick(polar(r+.004,a,z+.016),polar(r+.013,a,z+.016),.015,'iron',n=6)
    for i in (0,1,3,5,7):
        shutter=Joinery()
        window(shutter,0,-.423,.91,.148,.217)
        shutter.bevel_box(0,-.433,.892,.217,.066,.026,'oak',.005)
        for sign in (-1,1):
            for j in range(3):
                shutter.box(sign*(.083+j*.018),-.408,.918,.017,.019,.186,'wood')
        place(g,shutter,0,CY,yaw=i*pi/4)
    doorway(g,0,CY-.537,.13,.25,.435)
    for j in range(11):
        a=j*pi/11
        arch=Joinery()
        coords=[(r*cos(t),.43+r*sin(t)) for r,t in
                ((.137,a),(.179,a),(.179,a+pi/11-.014),(.137,a+pi/11-.014))]
        arch.front(coords,-.455,.067,'creamstone' if j%3==0 else 'ashlar')
        place(g,arch,0,0)
    for j in range(4):
        g.bevel_box(0,-.762+j*.083,.082,.382-j*.010,.148,.022+j*.015,'ashlar',.009)
    lamp(g,.242,-.32,.51)
    g.stick((0,-.143,AXLE[2]),AXLE,.131,'oak',n=14)


def cap(g):
    spun(g,0,CY,[(1.39,.398),(1.425,.479),(1.45,.485),(1.72,.174),(1.875,.027)],
         44,['wood','oak','oak','wood'])
    for course in range(6):
        t=course/6
        n=39-4*course
        z=1.443+.418*t
        lower=.489-.455*t
        upper=lower-.455/6
        for i in range(n):
            a=(i+.5*(course%2))*tau/n
            cladding(g,a+.002,a+tau/n-.002,
                     [(z,lower-.003,.023,1),(z+.009,lower+.003,.025,0),
                      (z+.082,upper,.021,1)],('heartwood','split_oak','heartwood','weathered','split_oak')[(i+course*3)%5])
    spun(g,0,CY,[(1.858,.048),(1.879,.047),(1.892,.027),(1.98,.009)],12,
         ['bronze','iron','wood'])
    g.front([(0,1.964),(.081,1.961),(.161,1.972),(.136,1.934),(.163,1.912),
             (.082,1.924),(0,1.923)],CY-.010,.008,'team')


def lean_to_and_hoist(g):
    # Raised on stone shoes, the shelter leaves the stacked flour sacks visible from the lane.
    for x in (.47,.81):
        for y in (-.14,.387):
            g.bevel_box(x,y,.084,.080,.079,.062,'stone',.010)
            g.stick((x,y,.13),(x,y,.63-(x-.47)*.45),.049,'oak',n=6)
    for y in (-.195,.007,.214,.431):
        g.stick((.41,y,.675),(.868,y,.465),.032,'wood')
    for j in range(3):
        for i in range(11):
            x=.423+j*.141
            y=-.207+i*.060
            z=.678-(x-.41)*.45+.006*sin(i*1.4+j)
            roof=Joinery()
            roof.bevel_box(0,0,0,.164,.065,.028,'slateblue' if (i+j)%4 else 'shale',.005)
            # Match the rafters' fall, including the overlapping noses of each row.
            for v in roof.verts:
                v.z-=.45*v.x
            place(g,roof,x,y,z)
    for x in (-.32,-.11):
        g.stick((x,.52,1.28),(x,.829,1.44),.041,'oak')
        g.stick((x,.47,1.454),(x,.851,1.454),.054,'wood')
    g.stick((-.367,.811,1.419),(-.070,.811,1.419),.031,'iron',n=10)
    g.stick((-.251,.811,1.419),(-.181,.811,1.419),.130,'wood',n=18)
    for x in (-.253,-.182):
        g.stick((x,.811,1.419),(x+.014,.811,1.419),.141,'iron',n=20)
    for y,z in ((.764,.662),(.865,.348)):
        g.stick((-.212,y,z),(-.212,y,1.414),.011,'cord',n=7)
    for j in range(5):
        g.bevel_box(-.211,.765,.607+j*.018,.143,.127,.026,'wood' if j%2 else 'oak',.005)
    for x in (-.27,-.15):
        g.stick((x,.76,.649),(-.212,.764,.715),.010,'cord',n=6)


def grain_yard(g):
    for i,(x,y,r,h) in enumerate(((.545,-.22,.114,.26),(.66,-.095,.112,.29),(.565,.034,.123,.33),
                                  (.655,.137,.106,.272),(-.61,.19,.116,.28))):
        rings=[]
        for f,s in ((0,.76),(.32,1),(.75,.91),(.91,.42),(.96,.25),(1,.38)):
            loop=[]
            for k in range(8):
                a=(k+.2*i)*tau/8
                width=s*r*(1+.065*sin(3*a+i))
                loop.append((x+width*cos(a)+f*.018,y+.81*width*sin(a),.081+h*f+.007*f*sin(3*a)))
            rings.append(loop)
        mats=['linen']+[tone for tone in ('linen','linen','linen','cord','linen') for _ in range(8)]+['linen']
        g.rings(rings,mats)
    # A spare working stone rests on sleepers. Model the eye as a through hole.
    for x in (-.747,-.566):
        g.stick((x,-.35,.104),(x,-.054,.104),.058,'wood',n=5)
    x,y = -.65,-.201
    for wedge in range(8):
        a,b = wedge*tau/8,(wedge+1)*tau/8
        outline = [(x+r*cos(t),y+r*sin(t)) for t,r in
                   ((a,.046),(a,.142),(b,.142),(b,.046))]
        g.horizontal(outline,.132,.079,'ashlar' if wedge%3 else 'stone')
        inner=(x+.055*cos(a+.12),y+.055*sin(a+.12),.212)
        outer=(x+.134*cos(a+.33),y+.134*sin(a+.33),.212)
        g.stick(inner,outer,.006,'mortar',n=3)


def sails(g):
    # Geometry is cut in axle-local coordinates, so the hub centre is exactly stationary.
    for blade in range(4):
        theta = .76+blade*pi/2
        def at(r,w,dy):
            return (r*sin(theta)+w*cos(theta),dy,r*cos(theta)-w*sin(theta))
        g.stick(at(.035,0,-.004),at(.875,0,-.004),.057,'wood',end_width=.026,n=6)
        for k in range(10):
            r=.238+.067*k
            g.stick(at(r,-.026,.004),at(r,.164+.077*r,-.009),.015,'oak',n=5)
        for j in range(4):
            w=.021+.061*j
            g.stick(at(.239,w*.82,.001),at(.865,w*1.085,-.014),.013,'wood',n=5)
        # The first two bays expose the lattice. Tension at each bolt rope makes
        # small alternating pockets of light across the broad linen surface.
        for panel in range(7):
            r0=.365+panel*.071
            pts, faces=[],[]
            for ir in range(5):
                u=ir/4
                r=r0+u*.068
                for iw in range(7):
                    v=iw/6
                    w=.012+(.149+.072*r)*v
                    belly=.016*sin(pi*u)*sin(pi*v)+.013*sin(pi*v)
                    pts.append(at(r,w,-.025-belly-.065*w))
            for ir in range(4):
                for iw in range(6):
                    j=ir*7+iw
                    faces.append((j,j+1,j+8,j+7))
            offset=len(g.verts)
            g.verts.extend(Vector(p) for p in pts)
            g.faces.extend(tuple(offset+i for i in f) for f in faces)
            g.materials.extend('team' if panel==2 and j//6==1 else 'linen' for j in range(len(faces)))
            for w in (.011,.167+.072*r0):
                g.stick(at(r0,w,-.034),at(r0+.067,w+.002,-.034),.008,'cord',n=5)
            for w in (.039,.142):
                g.stick(at(r0-.012,w,-.012),at(r0+.009,w,-.039),.007,'cord',n=5)
    for y1,y2,span,mat in ((-.11,-.065,.118,'bronze'),(-.066,.042,.144,'wood'),(.04,.114,.119,'iron')):
        g.stick((0,y1,0),(0,y2,0),span,mat,n=12)
    g.stick((0,-.129,0),(0,-.101,0),.079,'iron',n=8)


def build_mill(path):
    reset_scene()
    body,rotor=Joinery(),Joinery()
    plot(body,2)
    mill_tower(body)
    cap(body)
    lean_to_and_hoist(body)
    grain_yard(body)
    sails(rotor)
    remove_buried_faces(body)
    body_vertex_count=len(body.verts)
    place(body,rotor,*AXLE)
    paints=royal_palette()
    paints.update({tag:paint for tag,paint in palette(SHAKES).items() if tag in SHAKES})
    paints['cord']=paints['sap']
    obj=body.object('Mill tower',paints,ao=True)
    # Bake one painted atlas for the entire model, then separate the moving mesh.
    surfaces=PROFILE | dict.fromkeys(SHAKES,'wood')
    finish_pbr(obj,[surfaces[tag] for tag in body.materials],texture_size=1024)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    for v in obj.data.vertices:
        v.select = v.index >= body_vertex_count
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    cloth=next(o for o in bpy.context.scene.objects if o.type=='MESH' and o!=obj)
    cloth.name='Canvas_Sails'
    pivot=add_socket('Mill_Axle',AXLE)
    cloth.parent=pivot
    cloth.location=-Vector(AXLE)
    scene=bpy.context.scene
    scene.render.fps=24
    scene.frame_start,scene.frame_end=0,96
    for frame in (0,24,48,72,96):
        pivot.rotation_euler.y=tau*frame/96
        pivot.keyframe_insert(data_path='rotation_euler',index=1,frame=frame)
    action=pivot.animation_data.action
    action.name='idle'
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation='LINEAR'
    scene.frame_set(0)
    export_glb(str(path),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    directory,only=generator_args()
    for name in selected_assets(('mill_dark',),only,key=str):
        build_mill(directory/(name+'.glb'))
