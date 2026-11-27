"""Silver herring breach in parallel; bluefin circle a salt-white wake."""

from math import cos, sin, tau
from mathutils import Vector

from building_craft import Joinery, palette
from common_utils import make_pbr_material
from pbr_craft import finish_pbr


COLORS = {
    'silver': 'd2dbcd', 'pearl': 'f4e7c3', 'flank': '8fc2c3', 'dorsal': '386b76',
    'bluefin': '264f62', 'blue': '527f8a', 'gold': 'd8ad57', 'ink': '242935',
    'foam': 'e3f6ee', 'spray': 'e4f1dd',
}


def one_fish(mesh, position, yaw, pitch, scale, tuna):
    start = len(mesh.verts)
    # The snout narrows to the gape; the gill shoulders are the thickest station.
    stations = [(-.31,.007,.011),(-.28,.032,.035),(-.20,.068,.077),
                (-.12,.075,.095),(.015,.070,.084),(.14,.041,.045),(.225,.014,.021)]
    rings = []
    for y,w,h in stations:
        rings.append([(w*cos(tau*i/8)*(1.12 if tuna else .75),y,.013*cos(8*y)+h*sin(tau*i/8))
                      for i in range(8)])
    tags = ['pearl']
    for _ in stations[1:]:
        tags.extend(['blue' if tuna else 'flank', 'bluefin' if tuna else 'dorsal',
                     'bluefin' if tuna else 'dorsal', 'blue' if tuna else 'flank',
                     'silver','pearl','pearl','silver'])
    mesh.rings(rings,tags+['blue'])

    def blade(points, normal, color):
        # A creased fin catches light on both faces even at the grazing game-camera angle.
        offset = len(points)
        hub = tuple(sum(p[k] for p in points)/offset for k in range(3))
        mesh.solid(points+[tuple(hub[k]+normal[k] for k in range(3)),
                           tuple(hub[k]-normal[k] for k in range(3))],
                   [(i,(i+1)%offset,tip) for tip in (offset,offset+1) for i in range(offset)],color)

    tail_tip = .37 if tuna else .326
    blade([(0,.195,.017),(0,tail_tip,.125),(0,.291,.019),(0,.27,-.004),
           (0,tail_tip,-.117),(0,.193,-.018)],(.007,0,0),'gold' if tuna else 'dorsal')
    blade([(0,-.125,.082),(0,-.085,.167),(0,-.005,.117),(0,.072,.074)],(.007,0,0),'gold')
    for side in (-1,1):
        x = side*(.077 if tuna else .052)
        blade([(x,-.154,.006),(x+side*.071,-.012,-.049),(x+side*.024,-.059,-.036)],
              (0,.002,.003),'gold' if tuna else 'dorsal')
        for radius,color,relief in ((.018,'gold',.0018),(.010,'ink',.0033)):
            def flank(y,z):
                w=.032+(.068-.032)*(y+.28)/.08
                h=.035+(.077-.035)*(y+.28)/.08
                return w*(1.12 if tuna else .75)*(1-((z-.013*cos(8*y))/h)**2)**.5
            rim=[]
            for i in range(8):
                y=-.225+radius*cos(tau*i/8)
                z=.016+radius*sin(tau*i/8)
                rim.append((side*(flank(y,z)+relief),y,z))
            mesh.solid(rim+[(side*(flank(-.225,.016)+relief+.002),-.225,.016)],
                       [(i,(i+1)%8,8) for i in range(8)],color)
    if tuna:
        for j in range(3):
            y=.093+j*.043
            blade([(0,y,.073-j*.015),(0,y+.017,.099-j*.018),(0,y+.033,.061-j*.015)],
                  (.004,0,0),'gold')
    for v in mesh.verts[start:]:
        x,y,z = v*scale
        yy=y*cos(pitch)+z*sin(pitch)
        v.x=position[0]+x*cos(yaw)-yy*sin(yaw)
        v.y=position[1]+x*sin(yaw)+yy*cos(yaw)
        v.z=position[2]-y*sin(pitch)+z*cos(pitch)


def wake(mesh,cx,cy,rx,ry,start,end,width,height,count,tag='foam'):
    points=[]
    for i in range(count+1):
        t=i/count
        a=start+t*(end-start)
        spread=width*(.035+.965*sin(t*3.14159)**.55)
        for delta in (-spread,spread):
            points.append((cx+(rx+delta)*cos(a),cy+(ry+delta)*sin(a),
                           height+.0025*sin(3*a+.25)))
    # Winding explicitly upward; an open wake is an arc, not a solid pale disc.
    first=len(mesh.verts)
    mesh.verts.extend(Vector(p) for p in points)
    for i in range(count):
        k=first+2*i
        mesh.faces.append((k,k+1,k+3,k+2))
        mesh.materials.append(tag)


def school(tuna):
    mesh=Joinery()
    if tuna:
        for i,(yaw,scale) in enumerate(((.4,1.0),(2.0,.91),(3.4,1.07),(5.0,.88))):
            mesh_yaw = yaw+.16
            one_fish(mesh,(.41*cos(yaw),.36*sin(yaw),.135+.026*(i%2)),mesh_yaw,
                     .17 if i%2 else .30,scale,True)
        for j in range(3):
            for a,b in ((.16,2.63),(3.13,5.91)):
                wake(mesh,0,0,.46+j*.071,.40+j*.067,a+j*.47,b+j*.47,
                     .018-j*.003,.009+.003*j,23)
    else:
        for j,(x,y,z,yaw,tilt,scale) in enumerate((
            (-.34,.26,.24,-.28,.80,.77),(-.08,.31,.34,.30,.61,.83),
            (.26,.15,.18,.68,.47,.69),(-.26,-.14,.28,-.33,.53,.82),
            (.14,-.16,.33,.18,.65,.85),(.32,-.34,.115,-.18,.42,.59))):
            one_fish(mesh,(x,y,z),yaw,tilt,scale,False)
            tail_x=x-.22*scale*sin(yaw)
            tail_y=y+.22*scale*cos(yaw)
            wake(mesh,tail_x,tail_y,.098,.076,.14,5.88,.014,.012+j*.001,15)
            for side in (-1,1):
                h=.057+.025*((j+side)%3)
                mesh.rings([[(tail_x+side*.044+wx,tail_y+wy,.014) for wx,wy in
                             ((-.013,-.027),(.013,-.020),(.016,.018),(-.012,.020))],
                            [(tail_x+side*.075+wx*.23,tail_y+.036+wy*.23,h) for wx,wy in
                             ((-.013,-.027),(.013,-.020),(.016,.018),(-.012,.020))]],'spray')
        for j in range(2):
            wake(mesh,0,0,.54+j*.062,.49+j*.061,.31+j*.93,5.91+j*.93,
                 .010-j*.002,.005+j*.003,40)
    low = [min(p[k] for p in mesh.verts) for k in range(3)]
    high = [max(p[k] for p in mesh.verts) for k in range(3)]
    offset=Vector(((low[0]+high[0])*.5,(low[1]+high[1])*.5,low[2]))
    for p in mesh.verts:
        p -= offset
    obj=mesh.object('Bluefin tidal gyre' if tuna else 'Silver shallows',palette(COLORS),ao=True)
    foam=make_pbr_material('MAT_TRANSIENT_SEA_FOAM',(.78,.93,.92,1),.42)
    foam.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.69
    foam.diffuse_color=(.78,.93,.92,.69)
    foam.surface_render_method='DITHERED'
    finish_pbr(obj,['foam' if t=='foam' else 'berry_skin' if t in ('ink','spray') else 'armour'
                    for t in mesh.materials],emissive_materials={'foam':foam})
    return obj
