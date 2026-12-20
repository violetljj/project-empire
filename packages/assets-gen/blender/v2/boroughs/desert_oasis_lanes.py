"""Domestic joinery and cloth, set out relative to the street-facing wall.

Cloth loads converge on a small number of lashings. Windows taper out of the
lime render and are screened on the street, not just dark squares on a wall.
"""
from math import cos, pi, sin, tau

from desert_oasis_masons import archivolt, corners
from desert_oasis_silks import bougainvillea


def portal(k,x,y,w,h,reveal=.182,*,plinth=.047,finish='plaster'):
    """Carved entrance: timber leaves in shadow behind splayed stone jambs."""
    spring = plinth+h*.753
    r = w*.5
    apron = y-reveal
    thick = w*.174
    low = corners(x,y-reveal*.64,w+thick*2.68,reveal+.131,.034,.034)
    high = corners(x,y-reveal*.64,w+thick*2.55,reveal+.123,plinth+.066,.04)
    k.join(low,high,'sill')
    k.panel(high,'chalk')
    for s in (-1,1):
        u = x+s*(r+thick*.49)
        k.box((u,(apron+y)*.5+.015,(spring+plinth)*.5),
              (thick*1.084,reveal+.064,spring-plinth+.006),'lime')
        k.box((u,(apron+y)*.5+.014,spring-.023),
              (thick*1.275,reveal+.093,.069),'fossil')
    archivolt(k,x,apron,spring,r,h*.247,thick,reveal+.053,frame=finish)
    # The recessed fan light and the handle bridge both halves of the door.
    for i in range(8):
        def fan(j):
            return (x-r*cos(j*pi/8),y-.012,spring+h*.255*sin(j*pi/8))
        k.panel([(x,y-.012,spring),fan(i+1),fan(i)],'shade')
        if i in (1,3,5,7):
            k.beam((x,y-.028,spring),fan(i),.016,.021,'cut')
    k.door(x,y-.008,plinth+.044,w*1.047,h*.72)
    k.box((x,y-.054,spring-.307),(.02,.023,.59),'tar')
    k.box((x-.04,y-.057,spring-.339),(.051,.036,.041),'gold')


def oriel(k,x,y,z,w,h,*,axis=(1,0),projection=.119,paint='cut'):
    """A braced bay window with chamfered corners and a reed sun hood."""
    a,b = axis

    def pt(t,d,level):
        return x+t*a+d*b, y+t*b-d*a, z+level

    def ring(size,d,level):
        return [pt(u*w*size,v*d if v else -.043,level) for u,v in
                [(-.50,0.),(-.50,.722),(-.396,1.),(.396,1.),(.50,.722),(.50,0.)]]

    def tier(size,d,level):
        return ring(size,projection*d,level*h)

    k.extrude(tier(1.109,1.244,-.05),(0,0,.081),'oak')
    k.extrude(tier(.974,.859,.061),(0,0,h*.927),'shade')
    k.join(tier(1.06,1.13,.942),tier(1.106,1.312,1.072),'tar')
    k.panel(tier(1.106,1.312,1.072),paint)
    # Teak stiles and rails. The tilted uprights read at oblique angles too.
    for i in range(-2,3):
        u = w*i*.193
        k.beam(pt(u,projection*.916,.024),pt(u,projection*.974,h),.029,.031,paint)
    for level in (.206,.721,.94):
        k.beam(pt(-.434*w,projection,h*level),pt(.434*w,projection,h*level),.051,.035,'oak')
    for s in (-1,1):
        k.beam(pt(w*.491*s,projection*.488,0),pt(w*.491*s,projection*.488,h),.045,.044,paint)
        k.beam(pt(w*.325*s,-.034,-.142),pt(w*.325*s,projection,.036),.046,.051,'tar')


def sail(k,lf,rf,lb,rb,sag,fabric,edge):
    """A four-point fabric canopy. Short tails hang free below the sewn band."""
    def pt(u,v):
        x,y,z = [(a*(1-u)+b*u)*(1-v)+(c*(1-u)+d*u)*v for a,b,c,d in zip(lf,rf,lb,rb)]
        fall = sag*(2.72*u*(1-u)+2.1*v*(1-v))
        scallop = .014*sin(3.1*pi*u)**2
        return x,y+.041*u*(1-u),z-fall-scallop*(1.-v)

    for v in (0,1):
        for u in (0,1):
            x,y,z = pt(u,v)
            if v:
                k.beam((x,y-.029,z-.016),(x,y+.103,z-.018),.059,.054,'oak')
            else:
                k.beam((x+.036*(2*u-1),y+.016,.044),(x,y,z+.046),.046,.048,'oak')
                k.drum((x,y,z+.016),.039,.033,.033,6,'honey')
    us = [0,.049,.152,.245,.381,.517,.643,.781,.893,.957,1.]
    for i,(a,b) in enumerate(zip(us,us[1:])):
        for low,high in ((0,.063),(.063,.483),(.483,.921),(.921,1.)):
            mat = edge if i in (0,9) or not low else fabric
            k.sheet([pt(a,low),pt(b,low),pt(b,high),pt(a,high)],mat)
        def fringe(u,j):
            x,y,z = pt(u,0)
            return x,y-.023-.008*(j%2),z-.053-.035*sin(3*pi*u)**2
        k.sheet([pt(a,0),fringe(a,i),fringe(b,i+1),pt(b,0)],fabric)


def drying_line(k):
    """Skein dyes dry over the jars. Leave a gap in the centre at the door."""
    def tie(u):
        return (u,-.737+.019*u,1.162-.046*u-.11*(.728-u*u))

    for s in (-1,1):
        u,v,z = tie(.808*s)
        k.beam((u-.014*s,v,.036),(u,v,z+.049),.049,.058,'oak',True)
        k.beam((u,v,z-.034),(u-.085*s,-.186,.943),.034,.043,'cut')
    xs = [-.816,-.557,-.304,-.147,.191,.436,.68,.824]
    for a,b in zip(xs,xs[1:]):
        k.beam(tie(a),tie(b),.022,.024,'reed')
    for x,drop,m in ((-.688,.490,'madder'),(-.439,.694,'bluecloth'),(.567,.565,'honey')):
        def cloth(i,t):
            u,v,z = tie(x+.062*(i-2))
            fold = sin(i*2.189+.763*t)
            return (u+.022*fold*t+.051*t*t,v-.037*t+.033*fold,
                    z-drop*t+.017*t*fold+.007)
        for j in range(4):
            for a,b,paint in ((0,.324,m),(.324,.824,m),(.824,.897,'linen'),(.897,1.,m)):
                k.sheet([cloth(j,a),cloth(j,b),cloth(j+1,b),cloth(j+1,a)],paint)
        for i in (1,3):
            u,v,z = cloth(i,0.)
            k.beam((u,v-.025,z-.036),(u,v+.037,z+.029),.021,.031,'cut')
    for x,paint in ((-.621,'jade'),(.474,'clay')):
        jar(k,x,-.796,.048,.147,.301,paint)


def trailing_vine(k,x,y,z,r):
    """The tips of the bougainvillea trail from one shared, rooted stem."""
    root = (x,y+.071,z-.273*r)
    bougainvillea(k,x,y,z,r)
    for i in range(7):
        a = i*2.4+.37
        u,v = x+cos(a)*r*.51,y+sin(a)*r*.51
        h = z+r*(.49+.1*(i%2)-.131*i)
        k.beam(root,(u,v,h),.017,.016,'leaf')


def jar(k,x,y,z,r,h,paint='clay'):
    """Thrown earthenware. The opening is a true lip around a dark interior."""
    def ring(w,t):
        return [(x+r*w*cos(i*tau/11),y+r*w*sin(i*tau/11),z+h*t) for i in range(11)]

    old = ring(.493,0.)
    for size,t,m in ((.623,.103,paint),(.933,.356,paint),(1.,.523,paint),
                     (.997,.578,'copper'),(.898,.709,paint),(.506,.867,paint),
                     (.443,.93,paint),(.55,.97,paint),(.516,1.,paint),
                     (.361,1.,'fossil'),(.346,.83,'shade')):
        nxt = ring(size,t)
        k.join(old,nxt,m)
        old = nxt
    k.panel(old,'shade')
