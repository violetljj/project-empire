"""The imperial sun carriage, a painted game miniature based on concepts/trebuchet.png."""

from math import cos, pi, sin, tau
from mathutils import Vector
from imperial_siege_paint import paint_imperial_livery


def timber(brush, start, end, width, depth, tag='oak', enamel=False, caps=(True,True)):
    """Hewn timber with golden arrises and a hand-painted field on each broad side."""
    a, b = Vector(start), Vector(end)
    axis = (b-a).normalized()
    x = Vector((1, 0, 0))
    v = axis.cross(x).normalized()
    u = v.cross(axis).normalized()
    w, h = width/2, depth/2
    if not enamel:
        section = ((w,h),(-w,h),(-w,-h),(w,-h))
        brush.sections([[p+u*s+v*t for s,t in section] for p in (a,b)],tag,caps)
        return
    c = min(w, h)*.22
    section = [(w, h-c), (w-c, h), (-w+c, h), (-w, h-c),
               (-w, -h+c), (-w+c, -h), (w-c, -h), (w, -h+c)]
    tags = brush.mesh.face_materials
    first = len(tags)
    brush.sections([[p+u*s+v*t for s, t in section] for p in (a, b)], tag)
    if enamel:
        for j in (3, 7):
            tags[first+1+j] = 'trim'
        for j in (0, 2, 4, 6):
            tags[first+1+j] = 'gilt'


def rivet(brush, pos, r):
    brush.jewel(pos, (r*.55, r, r), 'gilt')


def wheels(mesh):
    r = .184
    for station, y in (('Front', -.476), ('Rear', .476)):
        for suffix, sign in (('L', -1), ('R', 1)):
            name = 'Wheel'+station+suffix
            x = sign*.327
            mesh.bone(name, (x, y, r), 'Chassis')
            b = mesh.brush(name)

            def point(offset, radius, angle):
                return (x+sign*offset, y+radius*cos(angle), r+radius*sin(angle))

            # Open wheel wells keep daylight visible between the seven hewn spokes.
            profile = [(-.032, .82*r), (-.032, r), (.034, r), (.034, .82*r)]
            for i in range(10):
                angle = pi/2+tau*i/10
                vertices = [point(dx, rad, a) for a in (angle, angle+tau/10) for dx, rad in profile]
                faces = [(j, (j+1)%4, (j+1)%4+4, j+4) for j in range(4)]
                b.solid(vertices, faces, 'wrought')
                if i%2 == 0:
                    theta = angle+pi/10
                    b.solid([point(.035, r*.86, theta), point(.035, r*.90, theta-.032),
                             point(.035, r*.95, theta), point(.035, r*.90, theta+.032)],
                            [(0,1,2,3)], 'gilt')
            for i in range(7):
                t = tau*i/7+.13
                half = .22
                near = [point(-.022, .044, t-half), point(-.015, .157, t-.077),
                        point(-.015, .157, t+.077), point(-.022, .044, t+half)]
                far = [point(.012, .044, t-half), point(.015, .157, t-.077),
                       point(.015, .157, t+.077), point(.012, .044, t+half)]
                b.solid(near+far, [(0,1,2,3),(7,6,5,4),(0,4,5,1),(2,6,7,3)], 'honey')
            b.rod((x-sign*.042, y, r), (x+sign*.044, y, r), .052, .056, 'wrought', 6)
            b.rod((x+sign*.044, y, r), (x+sign*.061, y, r), .044, .030, 'gilt', 6, (False, True))


def chassis(mesh):
    mesh.bone('Root', (0, 0, 0))
    mesh.bone('Chassis', (0, 0, .184), 'Root')
    b = mesh.brush('Chassis')
    for sx in (-.235, .235):
        timber(b, (sx, -.594, .209), (sx, .594, .209), .113, .118, enamel=True)
        for y in (-.534, .534):
            timber(b, (sx, y-.021, .209), (sx, y+.021, .209), .121, .124, 'wrought',caps=(False,False))
    for y in (-.476, .476):
        b.rod((-.328,y,.184),(.328,y,.184),.048,.048,'wrought',8,(False,False))
    for y in (-.50, .15, .50):
        b.solid([(x,v,z) for z in (.206,.256) for x,v in
                 ((-.24,y-.07),(.24,y-.07),(.24,y+.07),(-.24,y+.07))],
                [(0,1,2,3),(4,5,6,7),(0,1,5,4),(2,3,7,6)], 'oak')
    wheels(mesh)

    mesh.bone('Drum', (0,.15,.369), 'Chassis')
    drum = mesh.brush('Drum')
    for s in (-1,1):
        timber(b,(s*.163,.15,.215),(s*.163,.15,.413),.084,.118,'darkwood')
        drum.rod((s*.127,.15,.369),(s*.175,.15,.369),.088,.075,'gilt',8,(False,True))
    drum.rod((-.135,.15,.369),(.135,.15,.369),.066,.066,'rope',8,(False,False))
    for i in (-2,2):
        x = i*.039
        drum.rod((x-.007,.15,.369),(x+.007,.15,.369),.069,.069,'honey',8,(False,False))


def star(brush, sign, x, y, z, radius):
    """Faceted eight-point compass. Alternating long and short rays catch the light."""
    center = (x+sign*radius*.24, y, z)
    points = []
    for i in range(16):
        angle = tau*i/16
        r = radius*(.27 if i%2 else (.77 if i%4 else 1))
        points.append((x, y+r*cos(angle), z+r*sin(angle)))
    for i in range(16):
        brush.solid([center,points[i],points[(i+1)%16]],[(0,1,2)],'gilt' if i%2 else 'honey')


def sun_rose(brush, sign, cy, cz):
    profile = []
    for dx, size in ((.251,.158),(.270,.136)):
        ring = []
        for i in range(24):
            t = tau*i/24
            r = size*(.91+.09*cos(8*t+pi))
            ring.append((sign*dx,cy+r*cos(t),cz+r*sin(t)))
        profile.append(ring)
    brush.sections(profile,'gilt',(False,True))
    brush.mesh.face_materials[-1] = 'ivory'
    star(brush,sign,sign*.273,cy,cz,.126)
    rivet(brush,(sign*.305,cy,cz),.028)


def shield(brush, sign, x, y, z):
    outline = [(-.097,.089),(-.058,.109),(.066,.105),(.098,.078),(.084,-.012),
               (.052,-.074),(0,-.118),(-.069,-.061),(-.091,-.006)]
    sections = [[(x+sign*d,y+u*scale,z+v*scale) for u,v in outline]
                for d,scale in ((0,.98),(.015,1),(.027,.84))]
    brush.sections(sections,'gilt',(False,True))
    brush.mesh.face_materials[-1] = 'team'
    star(brush,sign,x+sign*.029,y,z,.066)


def gonfalon(mesh, sign, side):
    x, y, z = sign*.271,.221,.856
    base = mesh.brush('Crown')
    base.rod((x,y-.126,z),(x,y+.126,z),.014,.014,'gilt',6)
    name='Banner'+side
    mesh.bone(name,(x,y,z),'Crown')
    b=mesh.brush(name)
    # Radial folds flare towards the two pointed tails; a gold facing shows on reverse.
    cols=[]
    for i,(offset,drop) in enumerate(((-.105,.325),(-.054,.294),(0,.207),(.055,.298),(.105,.350))):
        dx=.011 if i%2 else -.003
        cols.append([(x+sign*.006,y+offset,z-.007),
                     (x+sign*(.021+dx),y+.044+offset*1.04,z-drop*.51),
                     (x+sign*(.035+dx*1.25),y+.105+offset*1.09,z-drop)])
    for i in range(4):
        for j in (0,1):
            p=[cols[i][j],cols[i+1][j],cols[i+1][j+1],cols[i][j+1]]
            # The runtime's team shader is front-sided. Give the two silk faces
            # separate positions and opposite, explicit winding even on a twisted fold.
            delta=Vector((.0015,0,0))
            b.solid([Vector(v)-delta for v in p]+[Vector(v)+delta for v in p],
                    [(0,1,2,3),(4,5,6,7)],'team')
            for index,desired_x in ((-2,-1),(-1,1)):
                face=mesh.faces[index]
                a,c,d=(mesh.vertices[n] for n in face[:3])
                if (c-a).cross(d-a).x*desired_x < 0:
                    mesh.faces[index]=tuple(reversed(face))
        a,c=Vector(cols[i][-1]),Vector(cols[i+1][-1]); d=Vector((sign*.0015,-.002,.014))
        b.solid([a+d,c+d,c,a],[(0,1,2,3)],'gilt')
    star(b,sign,x+sign*.045,y+.050,z-.125,.074)


def scaffold(mesh):
    mesh.bone('Crown',(0,0,.30),'Chassis')
    c=mesh.brush('Crown')
    for sign,side in ((-1,'L'),(1,'R')):
        for y in (-.476,.476):
            start=Vector((sign*.229,y,.254)); end=Vector((sign*.183,-.015,1.321))
            timber(c,start,end,.103,.128,enamel=True)
            for t in (.059,.78):
                timber(c,start.lerp(end,t),start.lerp(end,t+.034),.112,.139,'wrought',caps=(False,False))
        c.rod((sign*.145,-.015,1.300),(sign*.249,-.015,1.300),.090,.080,'wrought',10)
        sun_rose(c,sign,-.015,1.300)
        shield(c,sign,sign*.266,-.190,.899)
        gonfalon(mesh,sign,side)


def reliquary(mesh):
    y=-.616
    mesh.bone('Counterweight',(0,y,1.06),'Arm')
    b=mesh.brush('Counterweight')
    def ring(z,w,d):
        cut=.035
        return [(x,y+v,z) for x,v in ((-w+cut,-d),(w-cut,-d),(w,-d+cut),(w,d-cut),
                                       (w-cut,d),(-w+cut,d),(-w,d-cut),(-w,-d+cut))]
    b.sections([ring(.548,.145,.121),ring(.575,.174,.145),ring(.747,.174,.145)],'honey')
    for z in (.582,.730):
        b.sections([ring(z-.011,.178,.148),ring(z+.014,.178,.148)],'wrought',(False,False))
    for s in (-1,1):
        for d in (-.103,.103):
            y1=y+d
            timber(b,(s*.165,y1,.565),(s*.177,y1,.755),.019,.032,'wrought')
            rivet(b,(s*.190,y1,.731),.011)
        a=(s*.059,y,1.06)
        for d in (-.093,.093):
            timber(b,a,(s*.167,y+d,.750),.036,.034,'wrought')
    # Individually broken planes form an irregular mound above the coffer lip.
    for x,v,z,a,h,i in ((-.084,-.069,.770,.091,.073,1),(.076,-.077,.769,.097,.075,0),
                        (-.090,.069,.782,.090,.079,2),(.067,.061,.800,.099,.092,1),
                        (-.021,-.006,.838,.086,.085,3)):
        t=.32+i*.41
        rings=[]
        for k,s,dz in ((0,.8,-.55),(1,1,.08),(2,.61,.80)):
            rings.append([(x+a*s*(1+.10*sin(j*2+i))*cos(t+j*tau/5+k*.15),
                           y+v+a*s*.83*sin(t+j*tau/5+k*.15),
                           z+h*(dz+.19*sin(j*2+i+k))) for j in range(5)])
        b.sections(rings,('stone','plum','endgrain','stone')[i],(False,True))
    # The coffer is wider than its yoke. Taper the sloping iron straps into the pivot.
    for index in mesh.groups['Counterweight']:
        p=mesh.vertices[index]
        t=min(1,max(0,(1.06-p.z)/.16))
        p.x *= 1+.18*t
        p.y = y+(p.y-y)*(1+.23*t)
        p.z += (p.z-.750)*.19*t


def eagle(b):
    # The imperial bird is cut as a relief, with lifted primaries and a hooked beak.
    def plaque(profile,width,tag):
        b.plate([(0,y,z) for y,z in profile],(width,0,0),tag)
    plaque([(.757,1.705),(.820,1.711),(.863,1.753),(.881,1.800),(.916,1.813),
            (.949,1.793),(.940,1.821),(.907,1.835),(.865,1.831),(.844,1.801),
            (.815,1.788),(.774,1.776),(.724,1.778)],.041,'gilt')
    for sign in (-1,1):
        wing=[(.837,1.753),(.813,1.782),(.770,1.799),(.693,1.827),(.709,1.805),
              (.676,1.810),(.705,1.784),(.681,1.785),(.728,1.758),(.750,1.744),(.786,1.739)]
        b.plate([(sign*.021,y,z) for y,z in wing],(sign*.020,0,0),'gilt')
        for k in range(3):
            yy=.723+k*.023; zz=1.797-k*.004
            b.solid([(sign*.033,yy,zz),(sign*.033,yy+.057,zz-.027),
                     (sign*.033,yy+.068,zz-.026)],[(0,1,2)],'honey')
        b.jewel((sign*.022,.900,1.823),(.005,.007,.006),'ink')


def arm_and_sling(mesh):
    mesh.bone('Arm',(0,-.015,1.300),'Crown')
    b=mesh.brush('Arm')
    path = [(-.616,1.060,.101,.082),(-.369,1.146,.118,.096),(-.015,1.300,.136,.139),
            (.314,1.461,.111,.118),(.610,1.626,.079,.088),(.855,1.725,.053,.057)]
    rings=[]
    for y,z,w,h in path:
        rings.append([(sx*w/2,y+dz*h*.18,z+dz*h/2) for sx,dz in
                      ((1,.72),(.72,1),(-.72,1),(-1,.72),(-1,-.72),(-.72,-1),(.72,-1),(1,-.72))])
    start=len(mesh.face_materials)
    b.sections(rings,'honey')
    for i in range(len(rings)-1):
        for j in (1,3,7): mesh.face_materials[start+1+i*8+j]='trim'
        for j in (0,2,4,6): mesh.face_materials[start+1+i*8+j]='gilt'
    for y,z,w,h in (path[0],path[1],path[-2]):
        timber(b,(0,y-.014,z-.006),(0,y+.014,z+.006),w+.009,h+.010,'wrought',caps=(False,False))
    eagle(b)
    reliquary(mesh)
    mesh.bone('Sling',(0,.855,1.72),'Arm')
    s=mesh.brush('Sling')
    for sign in (-1,1):
        s.rod((sign*.011,.855,1.709),(sign*.023,.871+sign*.075,1.323),.010,.013,'rope',5)
        s.rod((sign*.023,.871+sign*.075,1.334),(sign*.026,.871+sign*.078,1.302),.016,.017,'gilt',5)
    rings=[]
    for z,wx,wy,rise in ((1.181,.016,.028,.004),(1.209,.046,.080,.012),
                          (1.272,.050,.093,.034)):
        rings.append([(wx*cos(j*tau/8),.871+wy*sin(j*tau/8),z+rise*abs(sin(j*tau/8))**2)
                      for j in range(8)])
    s.sections(rings,'oxhide',(True,True))
    for sign in (-1,1):
        for i in range(3):
            dy=(i-1)*.023
            s.solid([(sign*.049,.871+dy-.007,1.249),(sign*.049,.871+dy,1.251),
                     (sign*.049,.871+dy+.005,1.263)],[(0,1,2)],'gilt')


def make_trebuchet(mesh):
    paint_imperial_livery(mesh.palette['trim'])
    chassis(mesh)
    scaffold(mesh)
    arm_and_sling(mesh)
    # The runtime uses the nominal footprint. Scale all rigid pieces and bind pivots
    # together so the wheels stay circular and the silhouette fits a 1.5-tile cell.
    length=max(p.y for p in mesh.vertices)-min(p.y for p in mesh.vertices)
    scale=1.48/length
    for vertex in mesh.vertices:
        vertex *= scale
    for pivot,_parent in mesh.bones.values():
        pivot *= scale
