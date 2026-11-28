"""Courtyards and waterworks built from the M18-W2 orthographic sheets."""
from math import cos, pi, sin, tau
from building_craft import Joinery
from royal_masonry import place, spun
from m18_w2_civ_landmarks_courts_carving import (
    PAINT, arc_point, arch, courses, curve, flag, pitched, star, tiles,
)
from m18_w2_civ_landmarks_courts_palace import caravanserai_palace
from m18_w2_civ_landmarks_courts_cistern import aqueduct_cistern


def finial(g,x,y,z,size):
    spun(g,x,y,[(z,.85*size),(z+.034,size),(z+.062,.61*size),
                (z+.122,.57*size),(z+.19,.12*size)],8,['ca_ash','ca_cream','ca_pale','ca_cream'])
    for j in range(4):
        a=tau*j/4
        g.stick((x,y,z+.075),(x+.84*size*cos(a),y+.84*size*sin(a),z+.115),.024,'ca_pale',.008,n=5)
    g.pillar(x,y,z+.18,.017,.003,.043,'ca_gilt',8)


def lancet(g,x,y,z,r,h):
    jamb=h*.60
    contour=[(x-r,z),(x+r,z)]
    for i in range(17):
        u,v=arc_point(i/16,r,h-jamb,True)
        contour.append((x+u,z+jamb+v))
    g.front(contour,y,.025,'ca_glass')
    arch(g,x,y-.035,z,r,jamb,h-jamb,.022,.035,['ca_cream','ca_pale'],True)
    for s in (-.48,.48):
        a=x+s*r
        g.stick((a,y-.019,z),(a,y-.019,z+jamb),.013,'ca_pale',n=6)
        curve(g,[(a+(r*.4)*cos(pi*i/8),y-.022,z+.87*jamb+.17*h*sin(pi*i/8)) for i in range(9)],
              .008,'ca_cream',5)
    g.stick((x,y-.024,z),(x,y-.024,z+.85*h),.020,'ca_cream',n=7)
    g.box(x,y-.016,z-.025,r*2+.10,.085,.04,'ca_ash')


def rose(g,x,y,z,r):
    g.stick((x,y+.023,z),(x,y-.006,z),2*r,'ca_glass',n=48)
    def ring(rad,width,mat):
        curve(g,[(x+rad*cos(i*tau/36),y-.024,z+rad*sin(i*tau/36)) for i in range(36)],
              width,mat,6,True)
    for rad,width,mat in ((1.07,.018,'ca_ash'),(1.01,.026,'ca_cream'),(.937,.009,'ca_gilt'),
                          (.196,.016,'ca_pale'),(.122,.011,'ca_gilt')):
        ring(r*rad,width,mat)
    for j in range(8):
        a=tau*j/8
        pts=[]
        for k in range(20):
            t=tau*k/20
            d=r*(.545+.332*cos(t))
            tangent=.238*r*sin(t)*(.78+.26*cos(t))
            pts.append((x+d*cos(a)-tangent*sin(a),y-.035,z+d*sin(a)+tangent*cos(a)))
        curve(g,pts,.013,'ca_pale',5,True)
        curve(g,[(x+.90*r*cos(a+t),y-.032,z+.90*r*sin(a+t)) for t in (-.21,-.14,0,.14,.21)],.009,'ca_cream')


def church_portal(g,x,y):
    arch(g,x,y,.115,.25,.356,.343,.055,.134,['ca_pale','ca_cream','ca_ash'],True)
    for i in range(3):
        arch(g,x,y+.024*i,.115,.24-i*.024,.35,.328-i*.024,.018,.029,['ca_cream'],True)
    shape=[(x-.185,.108),(x+.185,.108)]
    for j in range(17):
        dx,dz=arc_point(j/16,.185,.267,True)
        shape.append((x+dx,.46+dz))
    g.front(shape,y+.075,.025,'ca_oak')
    for j in range(7):
        u=(j-3)*.05
        g.stick((x+u,y+.069,.12),(x+u,y+.069,.71-.15*abs(u)/.185),.006,'ca_shadow')
    for side in (-1,1):
        for h in (.239,.426):
            g.box(x+side*.088,y+.061,h,.144,.015,.018,'ca_iron')
    for j in range(3):
        g.bevel_box(x,y-.118+j*.051,.008,.65-j*.035,.13,.036*(j+1),'ca_pale',.009)


def chapel_wall(g,x,y,z,w,eave,angle,bays):
    part=Joinery()
    r=.122
    def window_void(u,h):
        return any(abs(u-w*((i+.5)/bays-.5))<r+.001 and .55<h<1.18 for i in range(bays))
    courses(part,0,0,z,w,eave-z,10,9,('ca_ash','ca_pale','ca_ash','ca_ash'),window_void)
    for i in range(bays):
        lancet(part,w*((i+.5)/bays-.5),-.011,.54,r,.68)
    for i in range(bays+1):
        u=w*(i/bays-.5)
        for h,base,thick in ((.03,.27,.185),(.30,.34,.151),(.64,.34,.115),(.98,.41,.080)):
            part.bevel_box(u,-thick/2,h,.124,thick+.04,base,'ca_ash',.009)
            part.bevel_box(u,-thick/2,h+base-.023,.143,thick+.074,.041,'ca_cream',.008)
        finial(part,u,-.017,1.39,.069)
    place(g,part,x,y,0,angle)


def cloister(g,x,y,span,n,angle):
    part=Joinery()
    for i in range(n):
        bay=span/n
        u=span*((i+.5)/n-.5)
        arch(part,u,-.053,.052,bay*.412,.343,.187,bay*.088,.113,
             ['ca_cream','ca_ash','ca_pale'],True,10,(.675,'ca_ash'))
        for dx in (-1,1):
            spun(part,u+dx*.465*bay,-.073,[(.064,.048),(.111,.048),(.128,.035),(.372,.027),(.392,.044)],
                 10,['ca_ash','ca_cream','ca_pale','ca_cream'])
    part.box(0,0,.654,span,.16,.042,'ca_cream')
    roof=Joinery()
    pitched(roof,0,0,.691,.32,span+.09,.17,2,max(10,round(span*13)),('ca_slate','ca_lip','ca_slate'))
    place(part,roof,0,.018,0,pi/2)
    place(g,part,x,y,0,angle)


def chapter_house(g):
    x,y=-.49,0
    w,d=1.48,2.39
    front,rear=y-d/2,y+d/2
    g.bevel_box(x,y,0,w+.15,d+.1,.094,'ca_ash',.022)
    g.box(x,y,.081,w,d,1.295,'ca_joint')
    g.front([(x-w/2,1.371),(x+w/2,1.371),(x,2.276)],front,d,'ca_pale')
    pitched(g,x,y,1.364,w+.116,d+.073,.927,11,20,('ca_slate','ca_lip','ca_slate','ca_slate'))
    for side in (-1,1):
        chapel_wall(g,x+side*w/2,y,.096,d,1.374,side*pi/2,4)
    for yy,yaw in ((front,0),(rear,pi)):
        facade=Joinery()
        def skipped(u,v):
            return (abs(u)<.282 and v<.805) or (u*u+(v-1.452)**2 < .37**2)
        courses(facade,0,-.004,.09,w,1.275,14,8,('ca_ash','ca_pale','ca_ash'),skipped)
        for s in (-1,1):
            facade.stick((s*.761,-.01,1.37),(0,-.01,2.302),.060,'ca_cream')
            facade.stick((s*.745,-.045,1.394),(0,-.045,2.301),.020,'ca_gilt',n=6)
            flag(facade,s*.545,-.044,1.065,.16,.56)
            finial(facade,s*.695,0,1.56,.060)
        if yaw==0:
            church_portal(facade,0,-.092)
            rose(facade,0,-.025,1.452,.366)
        else:
            for j in (-1,0,1): lancet(facade,.244*j,-.02,.43,.09,.71-.080*abs(j))
            facade.stick((0,0,1.50),(0,-.026,1.50),.35,'ca_glass',n=32)
            curve(facade,[(.181*cos(i*tau/32),-.030,1.50+.181*sin(i*tau/32)) for i in range(32)],
                  .014,'ca_cream',5,True)
            for j in range(4):
                a=tau*j/4
                curve(facade,[(.083*cos(a)+.070*cos(i*tau/12),-.032,
                               1.50+.083*sin(a)+.070*sin(i*tau/12)) for i in range(12)],.009,'ca_pale',5,True)
        lancet(facade,0,-.021,1.933,.053,.203)
        place(g,facade,x,yy,0,yaw)
    # Open fleche with exposed braces, gilt finial and weathered octagonal cap.
    sy=y+.29
    spun(g,x,sy,[(2.17,.148),(2.251,.146),(2.284,.175),(2.313,.157)],8,
         ['ca_oak','ca_gilt','ca_shadow'],pi/8)
    for j in range(8):
        a=(j+.5)*tau/8
        xx,yy=x+.133*cos(a),sy+.133*sin(a)
        g.stick((xx,yy,2.27),(xx,yy,2.563),.027,'ca_oak',n=6)
        q=a+tau/8
        g.stick((xx,yy,2.355),(x+.134*cos(q),sy+.134*sin(q),2.54),.010,'ca_gilt')
    spun(g,x,sy,[(2.55,.157),(2.58,.184),(2.629,.137),(2.87,.059),(3.017,.014)],8,
         ['ca_gilt','ca_slate','ca_slate','ca_lip'],pi/8)
    g.stick((x,sy,2.991),(x,sy,3.136),.020,'ca_gilt',n=8)
    g.stick((x-.04,sy,3.101),(x+.04,sy,3.101),.016,'ca_gilt',n=8)
    # Open-air garth and three roofed walks connect to the lower part of the nave.
    cx,cy=.815,.125
    g.box(cx,cy,0,1.20,2.35,.048,'ca_joint')
    tiles(g,cx,cy,.043,1.17,2.33,7,13,('ca_ash','ca_pale','ca_ash','ca_rose'))
    for yy in (-1.00,1.23): cloister(g,.80,yy,1.08,3,0)
    cloister(g,1.289,.116,2.145,5,pi/2)
    spun(g,.77,.14,[(.058,.155),(.106,.15),(.144,.171),(.151,.134),(.081,.13)],8,
         ['ca_ash','ca_cream','ca_pale','ca_joint'])
