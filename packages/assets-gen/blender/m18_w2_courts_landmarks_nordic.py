"""Frostwolf Thing Hall. Fish-tail slates, a pierced lantern and gilt Urnes interlace."""
from math import cos, pi, sin, tau
from mathutils import Vector

from building_craft import Joinery
from royal_masonry import clipped, crest_banner, place, spun
from gen_m10_nordic_hall import (SLATES, brazier, court, dragon, face, hall_side,
                                shield, watchtower, window)


def cable(g, points, radius, tag, sides=5):
    """A continuous moulding with an elliptical section and tangent-correct bends."""
    path=[Vector(p) for p in points]
    loops=[]
    for i,p in enumerate(path):
        axis=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        ref=Vector((0,1,0)) if abs(axis.y)<.85 else Vector((0,0,1))
        u=axis.cross(ref).normalized()
        v=axis.cross(u)
        loops.append([p+radius*(u*cos(a*tau/sides)+v*.84*sin(a*tau/sides)) for a in range(sides)])
    g.rings(loops,tag)


def plait(g, x, y, z, width, height, repeats):
    """The two spits pass over and under each other at their crossings."""
    g.bevel_box(x,y+.024,z-height*.56,width+.028,.038,height*1.12,'tar',.008)
    for phase in (0,pi):
        route=[]
        for i in range(repeats*12+1):
            t=i/(repeats*12)
            a=t*tau*repeats+phase
            route.append((x+(t-.5)*width,y-.008*cos(a),z+height*.40*sin(a)))
        cable(g,route,.0115,'ridge',5)
    for s in (-1,1):
        g.stick((x-width*.5,y,z+s*height*.5),(x+width*.5,y,z+s*height*.5),
                .013,'carving',n=5)


def slate_roof(g, x, y, z, width, length, rise, rows, columns, throat=.008):
    """Convex fish-tail slates. The low row exposes the lap joint on six shoulders."""
    roof=Joinery()
    w=width/2
    for side in (-1,1):
        def p(t,v,lift):
            return (side*(w-(w-throat)*t),v,z+rise*(.79*t+.21*t*t)+lift)
        face(roof,[p(0,-length/2,-.025),p(0,length/2,-.025),
                   p(1,length/2,-.025),p(1,-length/2,-.025)],'fascia',(side,0,1))
        for row in range(rows):
            edges=[-length/2]+[(i+.5*(row%2))*length/columns-length/2
                   for i in range(columns) if i+.5*(row%2)>0]+[length/2]
            for i,(a,b) in enumerate(zip(edges,edges[1:])):
                v=(a+b)/2
                h=(b-a)*.49
                # Slightly projecting rounded tail, crowned centre line and a shadow under the rim.
                polygon=[(-1,.25),(-.80,.079),(-.40,-.025),(0,-.065),(.40,-.025),
                         (.80,.079),(1,.25),(1,1.05),(-1,1.05)]
                lip=.017+.002*sin(2*i+row)
                crown=p((row+.58)/rows,v,lip+.005)
                boundary=[p((row+t)/rows,v+h*e,lip*(1.13-.66*t)) for e,t in polygon]
                tag=SLATES[(i*5+row*11+int(side)+i//5)%len(SLATES)]
                start=len(roof.verts)
                roof.verts.extend(Vector(b) for b in [crown]+boundary+
                                  [(xx,yy,zz-.014) for xx,yy,zz in boundary[:7]])
                for j in range(9):
                    indices=(0,j+1,(j+1)%9+1)
                    if side<0:
                        indices=indices[::-1]
                    roof.faces.append(tuple(start+k for k in indices))
                    roof.materials.append(tag)
                for j in range(6):
                    indices=(j+2,j+1,10+j,11+j)
                    if side<0:
                        indices=indices[::-1]
                    roof.faces.append(tuple(start+k for k in indices))
                    roof.materials.append('fascia')
        for end in (-1,1):
            rail=[p(j/8,end*(length/2+.013),.028) for j in range(9)]
            cable(roof,rail,.034,'carving',7)
        roof.stick(p(0,-length/2,-.018),p(0,length/2,-.018),.058,'heartwood',n=6)
    place(g,roof,x,y)


def timber_gable(g,width,base,rise,y):
    g.front([(-width/2,base),(width/2,base),(0,base+rise)],y,.044,'tar')
    for i in range(-6,7):
        x=width*i/15
        h=rise*(1-abs(x*2/width))
        g.box(x,y-.015,base+.008,width*.058,.025,max(.01,h-.028),'cedar' if i%3 else 'heartwood')
    for side in (-1,1):
        g.stick((side*width*.46,y-.04,base+.03),(0,y-.04,base+rise-.03),.042,'gilding',n=6)


def carved_entries(g):
    for y in (-1.43,-1.01):
        for s in (-1,1):
            x=s*.48
            spun(g,x,y,[(.66,.098),(.73,.104),(.78,.083),(1.27,.063),
                         (1.32,.083),(1.36,.086),(1.41,.073)],10,
                 ['coping','carving','cedar','carving','gilding','tar'])
            for phase in (0,pi):
                cable(g,[(x+.073*cos(phase+tau*j/14),y+.073*sin(phase+tau*j/14),.79+j*.446/14)
                         for j in range(15)],.013,'carving',5)
            g.stick((x,y,1.18),(s*.27,y,1.40),.058,'heartwood')
    for s in (-1,1):
        crest_banner(g,s*.56,-1.484,1.386,.209,.502)
        g.bevel_box(s*.177,-1.022,.671,.345,.043,.678,'heartwood',.019)
        for j in range(4):
            g.box(s*(.035+j*.083),-1.053,.698,.064,.016,.62,'cedar')
        for h in (.78,1.18):
            g.box(s*.18,-1.067,h,.295,.028,.027,'iron')
        cable(g,[(s*.175+.088*sin(j*pi/6),-1.081,.723+j*.571/18) for j in range(19)],
              .012,'ridge',5)
    timber_gable(g,1.33,1.409,.641,-1.53)
    slate_roof(g,0,-1.11,1.397,1.46,.888,.714,6,8)
    for s in (-1,1):
        dragon(g,s*.55,-1.535,1.583,.78,0 if s>0 else pi)
    plait(g,0,-1.583,1.473,.813,.091,4)


def tower(g,x,y,height):
    # Traditional drum and open timber lantern; the shingled conic cap has actual staggered tails.
    t=Joinery()
    watchtower(t,0,0)
    for row in range(6):
        n=22-2*row
        for j in range(n):
            a=(j+.5*(row%2))*tau/n
            def p(t,off):
                r=.451*(1-t*.147)**1.30+.004
                ang=a+off*tau/n*.493
                return (r*cos(ang),r*sin(ang),1.942+t*.100)
            trim=[p(row-.07,0),p(row+.10,.73),p(row+.26,1),p(row+1.03,1),
                  p(row+1.03,-1),p(row+.26,-1),p(row+.10,-.73)]
            face(t,trim,SLATES[(j+row*3)%7],(cos(a),sin(a),1))
    for side in range(8):
        ang=(side+.5)*tau/8+pi/8
        bays=Joinery()
        plait(bays,0,0,1.448,.231,.068,1)
        place(t,bays,.288*cos(ang),.288*sin(ang),0,ang+pi/2)
    crest_banner(t,0,-.365,1.294,.232,.594)
    for point in t.verts:
        point.z=.14+(point.z-.14)*height
    place(g,t,x,y)


def great_hall(g):
    court(g)
    # Drive the nave along the slope towards the front porch. The partial lower roof
    # leaves an actual central opening for the tall, windowed clerestory.
    g.box(0,.14,.665,2.43,2.31,.818,'tar')
    for x,y,length,yaw in ((0,-1.025,2.37,0),(0,1.301,2.37,pi),
                           (1.218,.14,2.27,pi/2),(-1.218,.14,2.27,-pi/2)):
        panel=Joinery()
        hall_side(panel,length,6,.792,.671,False)
        for j in range(6):
            at=(j-2.5)*length/6
            shield(panel,at,-.084,.905,.120,j)
            for s in (-1,1):
                panel.stick((at+s*.063,-.018,1.087),(at-s*.064,-.018,1.286),.012,'iron')
        plait(panel,0,-.058,.742,length-.038,.115,8)
        place(g,panel,x,y,0,yaw)
    slate_roof(g,0,.14,1.496,2.72,2.586,.679,8,17,.515)
    # Close the ends to the actual concave apron profile, with a flashed sill
    # between the two rakes. The clerk's gallery rises behind this leaded landing.
    for end in (-1,1):
        section=[(-1.36,1.472),(1.36,1.472)]
        for sign,stops in ((1,range(5)),(-1,range(4,-1,-1))):
            for j in stops:
                t=j/4
                section.append((sign*(1.36-.845*t),1.496+.679*(.79*t+.21*t*t)))
        yy=.14+end*1.276
        g.front(section,yy,.022,'cedar')
        g.box(0,.14+end*1.102,2.149,1.035,.379,.032,'fascia')
        plait_end=Joinery()
        plait(plait_end,0,0,1.609,2.10,.099,7)
        place(g,plait_end,0,yy+end*.031,0,pi if end>0 else 0)
        for sign in (-1,1):
            g.stick((sign*.87,yy+end*.032,1.52),(sign*.20,yy+end*.032,2.10),
                    .046,'carving',n=5)
    g.box(0,.14,2.089,.988,1.854,.609,'tar')
    for side in (-1,1):
        part=Joinery()
        for j in range(8):
            u=(j-3.5)*.24
            window(part,u,0,2.207,.189,.400)
            part.stick((u-.109,-.04,2.103),(u-.109,-.04,2.709),.042,'heartwood',n=6)
            for k in (-1,1):
                part.stick((u+k*.103,-.05,2.527),(u+k*.049,-.05,2.673),.026,'carving')
        plait(part,0,-.045,2.206,1.93,.079,7)
        for k in range(6):
            u=(k-2.5)*.323
            part.stick((u,-.02,2.358),(u,-.174,2.086),.047,'carving',.060,n=5)
        place(g,part,side*.504,.14,0,side*pi/2)
    for end in (-1,1):
        timber_gable(g,1.57,2.686,.607,.14+end*1.089)
    slate_roof(g,0,.14,2.684,1.65,2.258,.657,7,16)
    for side in (-1,1):
        trim=Joinery()
        plait(trim,0,0,3.352,2.218,.085,9)
        place(g,trim,side*.024,.14,0,pi/2*side)
    for end in (-1,1):
        dragon(g,0,.14+end*1.105,3.359,1.14,end*pi/2)
    carved_entries(g)
    tower(g,-1.47,-.93,1.10)
    tower(g,1.47,.99,1.25)
    for side in (-1,1):
        brazier(g,side*.78,-1.67)
