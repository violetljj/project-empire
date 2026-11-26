"""Octagonal grist mill with a shingled boat cap and four continuously turning cloth sails."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, doorway, plot, window
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, place, remove_buried_faces, royal_palette, spun


CY = .14
AXLE = (0, -.56, 1.20)


def mill_tower(g):
    # Eight real wall planes. Staggered stones follow each battered face all the way around.
    spun(g,0,CY,[(.075,.530),(.15,.552),(.64,.485),(.685,.497)],8,
         ['mossstone','mortar','creamstone'],pi/8)
    for side in range(8):
        angle = side*pi/4
        for row in range(4):
            z = .11+row*.133
            r = (.551-row*.015)*cos(pi/8)
            width = (.551-row*.015)*2*sin(pi/8)
            cuts = (0,.47,1) if row%2==0 else (0,.24,.74,1)
            for index,(a,b) in enumerate(zip(cuts,cuts[1:])):
                stone = Joinery()
                x1,x2 = (a-.5)*width+.003,(b-.5)*width-.003
                color = ('ashlar','stone','creamstone','ashlar','mossstone')[(side+row+index*3)%5]
                # The continuous mortar drum closes these stones from behind.
                # Only the chipped face, bevels and reveals can catch light.
                front = [(x1+.010,-r-.010,z+.005),(x2-.012,-r-.010,z+.006),
                         (x2-.005,-r-.010,z+.020),(x2-.012,-r-.010,z+.117),
                         (x1+.011,-r-.010,z+.119),(x1+.004,-r-.010,z+.105)]
                back = [(x2,-r+.007,z+.015),(x2,-r+.007,z+.126),
                        (x1+.005,-r+.007,z+.127),(x1,-r+.007,z+.014)]
                stone.solid(front+back,[(0,1,2,3,4,5),(2,6,7,3),(3,7,8,4),(5,4,8,9),(0,5,9)],color)
                place(g,stone,0,CY,yaw=angle)
    spun(g,0,CY,[(.64,.505),(.70,.502),(.75,.460),(1.35,.361),(1.40,.390)],8,
         ['wood','oak','plaster','wood'],pi/8)
    for i in range(8):
        a = pi/8 + i*pi/4
        g.stick((.46*cos(a),CY+.46*sin(a),.72),(.366*cos(a),CY+.366*sin(a),1.37),
                .045,'wood',end_width=.039)
        part = Joinery()
        if i in (0,2,4,6):
            window(part,0,-.388,.858,.191,.294)
            part.box(0,-.424,.984,.155,.020,.019,'oak')
            for sign in (-1,1):
                part.box(sign*.112,-.394,.855,.030,.025,.296,'slateblue')
        else:
            part.stick((-.138,-.422,.74),(.113,-.358,1.31),.037,'oak')
        place(g,part,0,CY,yaw=i*pi/4)
    doorway(g,0,CY-.493,.133,.258,.425)
    for i in range(3):
        clipped(g,0,-.685+i*.092,.081+i*.017,.356-i*.014,.135,.031,'ashlar',.017)
    lamp(g,.246,-.29,.48)
    g.stick((0,-.165,AXLE[2]),AXLE,.127,'wood',n=10)


def cap(g):
    # Swept coopered roof. Ridge and eaves both lift at the two gable ends.
    def point(side,t,v,lift=0):
        x=side*(.021+.461*t)*(1-.10*v*v)
        y=CY+.51*v
        z=1.39+.434*(1-t**1.78)+.050*v*v+.023*t**4+lift
        return (x,y,z)
    for side in (-1,1):
        g.solid([point(side,0,-1),point(side,1,-1),point(side,1,1),point(side,0,1)],
                [(0,1,2,3)],'wood')
        for row in range(5):
            cuts = [-1]+[(-1+(i+(1 if row%2==0 else .5))/5*2) for i in range(5)
                         if i+(1 if row%2==0 else .5)<5]+[1]
            for col,(v,w) in enumerate(zip(cuts,cuts[1:])):
                t=row/5; end=(row+1)/5
                tone=('tile','red','tile','ember','tile','red')[(row*3+col*5+(side==1))%6]
                lip=[point(side,end,v+.004,.012),point(side,end+.014,(v+w)/2,.017),
                     point(side,end,w-.004,.010)]
                back=[(x,y,z-.024) for x,y,z in lip]
                pts=[point(side,t,v,.016),point(side,t,w,.016)]+lip+back
                g.solid(pts,[(0,1,3),(0,3,2),(1,4,3),(2,3,6,5),(3,4,7,6)],
                        [tone,tone,tone,'wood','wood'])
        for end in (-1,1):
            # Boarded gable closes the curved cap behind the windshaft.
            curve=[point(side,j/5,end) for j in range(6)]
            g.solid(curve+[(curve[-1][0],curve[-1][1],1.36),(0,curve[-1][1],1.36)],
                    [tuple(range(8))],'oak')
            for i in range(5):
                g.stick(curve[i],curve[i+1],.035,'wood',n=5)
    for j in range(7):
        v,w = -1+j*2/7,-1+(j+1)*2/7
        g.stick((0,CY+.51*v,1.843+.05*v*v),(0,CY+.51*w,1.843+.05*w*w),
                .075,'tile' if j%2 else 'red',n=7)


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
        theta = .43+blade*pi/2
        def at(r,w,dy):
            return (r*sin(theta)+w*cos(theta),dy,r*cos(theta)-w*sin(theta))
        g.stick(at(.035,0,-.004),at(.875,0,-.004),.057,'wood',end_width=.026,n=6)
        for k in range(7):
            r=.262+.094*k
            g.stick(at(r,-.020,-.002),at(r,.156+.067*r,-.018),.019,'oak')
        for w in (.113,.199):
            g.stick(at(.255,w*.80,-.010),at(.855,w*1.07,-.021),.016,'oak')
        # Partial boarding at the hub gives way to billowing canvas at the tip.
        widths=(.035,.115,.203)
        radii=(.351,.470,.590,.658,.765,.844)
        for band,(a,b) in enumerate(zip(radii,radii[1:])):
            for j in range(2):
                panel=[]
                for r in (a,b):
                    for k in (j,j+1):
                        w=widths[k]*(.76+.26*r)
                        belly=.022*sin((r-.351)/.493*pi)+(.024 if k==1 else 0)
                        panel.append(at(r,w,-.031-belly-.07*w))
                front=[panel[i] for i in (0,1,3,2)]
                faces=[(0,1,2,3),(4,7,6,5),(0,4,5,1)] if band==0 else [(0,1,2,3),(4,7,6,5)]
                faces.append((3,7,4,0) if j==0 else (1,5,6,2))
                if band==len(radii)-2:
                    faces.append((2,6,7,3))
                g.solid(front+[(x,y+.010,z) for x,y,z in front],faces,'team' if band==2 else 'linen')
        for r in (.35,.66,.843):
            g.stick(at(r,.013,-.022),at(r,.041,-.044),.012,'cord',n=5)
    for y1,y2,span,mat in ((-.11,-.065,.118,'bronze'),(-.066,.042,.144,'wood'),(.04,.114,.119,'iron')):
        g.stick((0,y1,0),(0,y2,0),span,mat,n=12)
    g.stick((0,-.129,0),(0,-.101,0),.079,'iron',n=8)


def build_mill(path):
    reset_scene()
    body,rotor=Joinery(),Joinery()
    plot(body,2)
    mill_tower(body)
    cap(body)
    grain_yard(body)
    sails(rotor)
    remove_buried_faces(body)
    body_vertex_count=len(body.verts)
    place(body,rotor,*AXLE)
    paints=royal_palette()
    paints['cord']=paints['sap']
    obj=body.object('Mill tower',paints,ao=True)
    # Bake one painted atlas for the entire model, then separate the moving mesh.
    finish_pbr(obj,[PROFILE[tag] for tag in body.materials])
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
