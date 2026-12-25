"""Hall of Hammers: charging walk, riveted hot pipes and a rolling hoist."""
from math import cos, sin,tau
from gauge import point, polar, jewel, lathe, board, fillet, spoke


def stack(k):
    x,y=-.071,1.944
    def p(i,r,h):
        return polar(x,y,r,h,tau*i/32)
    for i in range(32):
        # The charging walk tucks below the lower iron hoop. A shaft-sized
        # hole is left open both above and below the rim.
        a,b=p(i,1.311,4.908),p(i+1,1.311,4.908)
        k.extrude([p(i,.953,4.908),a,b,p(i+1,.953,4.908)],(0,0,.084),
                  'millscale' if i%2 else 'iron')
        k.beam(p(i,1.26,5.384),p(i+1,1.26,5.384),.047,.047,'cut')
        k.beam(p(i,1.261,5.176),p(i+1,1.261,5.176),.022,.026,'millscale')
        if i%2==0:
            k.beam(p(i,1.257,4.924),p(i,1.261,5.409),.046,.044,'iron')
            k.beam(p(i,1.039,4.496),p(i,1.286,4.937),.067,.073,'iron')
            k.drum(p(i,1.261,5.395),.044,.036,.062,6,'bronze')
    for j in range(10):
        t=tau*(j+.5)/10
        a,b=sin(t),-cos(t)
        for z,r in [(4.912,1.031),(6.494,.848),(6.835,.987)]:
            f=point((x+r*a,y+r*b,z),(a,b))
            board(k,f,0,0,.008,.161,.154,.067,'millscale')
            jewel(k,f,0,0,.038,.057,.059,'bronze',6)
        # The blast vents run down into the shoulders; there is no solid
        # lid across the glow. These flutes stand off the hot firebricks.
        if j%2==0:
            path=[(x+r*a,y+r*b,h) for r,h in [(.993,4.985),(.981,5.322),(.875,6.291),
                                              (.859,6.52),(.998,6.755)]]
            fillet(k,path,.046,'bronze',8)
        for i in range(3):
            l=tau*((j-.5)+i/3)/10
            r=tau*((j-.5)+(i+.926)/3)/10
            def q(t,radius):
                return polar(x,y,radius,7.024,t)
            k.extrude([q(l,.728),q(l,1.046),q(r,1.046),q(r,.728)],
                      (0,0,.094+.016*sin(17*i+j)),'granite' if (i+j)%3 else 'sill')
    for sign in (-1,1):
        o=x+1.311*sign
        path=[(o,1.176,2.656),(o,1.176,3.727),(o,1.261,3.926),(o,1.521,4.079),
              (x+1.128*sign,1.679,4.079),(x+.816*sign,1.711,4.079)]
        fillet(k,path,.166,'copper',12)
        for z in (3.386,3.64):
            k.drum((o,1.176,z),.187,.187,.081,12,'millscale')
    # Rock ladder to the charging gallery.
    for h in range(13):
        z=3.057+h*.176
        k.beam((x-.173,3.176,z),(x+.173,3.176,z),.044,.043,'bronze')
    for s in (-1,1):
        k.beam((x+s*.181,3.169,2.947),(x+s*.181,3.169,5.622),.058,.06,'millscale')
        k.beam((x+s*.181,3.169,5.599),(x+s*.181,2.992,5.459),.056,.05,'iron')


def winding(k):
    x,y,z=1.913,-.998,6.553
    f=point((x,y-1.108,z),(0,-1))
    # Crown gear and the flexible winding cable behind it. Overhanging
    # tooth faces are separate from the wide lands at the root.
    for j in range(36):
        t=j*tau/36
        spoke(k,f,t,(1.116,1.248),.052,.161,-.146,'millscale')
        jewel(k,f,1.023*cos(t),1.023*sin(t),.003,.048,.051,'bronze',6)
        a=(j+1)*tau/36
        k.beam(f(.873*cos(t),.873*sin(t),.011),f(.873*cos(a),.873*sin(a),.011),
               .049,.046,'gold')
    for j in range(6):
        t=j*tau/6
        for s in (-1,1):
            k.beam(f(.402*cos(t),.402*sin(t),-.034),
                   f(.907*cos(t+s*.383),.907*sin(t+s*.383),-.093),.044,.072,'bronze')
    path=[]
    for j in range(16*15+1):
        a=tau*j/16
        path.append((x+.314*cos(a),y-.374+j*.0034,z+.314*sin(a)))
    fillet(k,path,.024,'cut',5)
    for s in (-1,1):
        for i in range(11):
            # Alternating iron clamps on each timber leg.
            h=1.379+.466*i
            xx=x+s*(1.031-.065*h)
            yy=y-(1.106-.073*h)
            f=point((xx,yy-.13,h),(0,-1))
            board(k,f,0,0,0,.226,.095,.044,'millscale')
            for q in (-1,1):
                jewel(k,f,q*.065,0,.018,.026,.026,'gold',6)
        # A rope ladder occupies the face away from the bucket.
        k.beam((x+s*.331,y+1.272,.518),(x+s*.331,y+.881,6.606),.039,.043,'cut')
        for h in (3.088,4.958,6.507):
            u=x+s*.331
            k.beam((u,y+1.106-.073*h,h),(u,y+1.294-.064*(h-.518),h),.082,.081,'iron')
    for j in range(22):
        h=.734+j*.258
        u=y+1.272-.064*(h-.518)
        k.beam((x-.348,u,h),(x+.348,u,h),.056,.048,'oak')


def stream(k):
    f=point((-2.952,.201,2.349),(-1,0))
    # Braced oak paddle ring. A bronze pin and washer belong to every stave.
    for j in range(32):
        t=j*tau/32
        for r in (1.698,1.928):
            u,v=r*cos(t),r*sin(t)
            jewel(k,f,u,v,.018,.061,.061,'millscale',8)
            jewel(k,f,u,v,.052,.032,.032,'gold',6)
        spoke(k,f,t,(1.661,1.962),.038,.041,-.016,'iron')
    for sign in (-1,1):
        for j in range(9):
            f=point((.49*sign,-.864,2.592),(sign,0))
            jewel(k,f,.161*cos(j*tau/9),.161*sin(j*tau/9),.246,.029,.029,'gold',6)
    for i in range(12):
        f=point((-3.392,.201,2.349),(-1,0))
        t=i*tau/12
        jewel(k,f,.251*cos(t),.251*sin(t),-.012,.046,.046,'gold',6)
    # Inlaid fish-scale plate running above the millrace, on the fork of the sluice.
    for s in (-1,1):
        for j in range(11):
            y=.954+j*.211
            lathe(k,-2.521+s*.509,y,[(4.657,.038,'millscale'),(5.131,.032,'millscale'),
                                     (5.171,.051,'gold')],6)
        k.beam((-2.521+s*.509,.949,5.155),(-2.521+s*.509,3.145,5.155),.057,.067,'oak')


def gantry(k):
    # U-shaped suspended carriage under the winding drum. The twin chains
    # rotate by a quarter-turn between links; each runs round a forged eye.
    for side in (-1,1):
        x,y=1.913+.306*side,-.998
        for i in range(17):
            t=.15*i
            h=3.989+t
            f=point((x,y,h),(0,-1) if i%2 else (1,0))
            fillet(k,[f(.055*cos(j*tau/8),.116*sin(j*tau/8)) for j in range(9)],.018,'millscale',5)
        for j in range(4):
            x=1.913+side*(.358+j*.029)
            k.box((x,-.998,3.121+j*.119),(.08,.852+j*.03,.046),'bronze')
    for i in range(6):
        x=1.913+(i-2.5)*.121
        k.box((x,-1.466,3.326),(.071,.084,.381),'cut')
    # Paired water channels carry an iron gate. Clear the wheel's rear lip.
    for j in range(4):
        z=2.639+j*.478
        for sign in (-1,1):
            x=-2.521+.59*sign
            k.box((x,3.118,z),(.276,.304,.086),'millscale')
            jewel(k,point((x,3.271,z),(0,1)),0,0,0,.047,.046,'bronze')
    # Turned pump rods leave a band of daylight free above the hammer.
    for s in (-1,1):
        x=.479*s
        z=2.794
        for j in range(2):
            y=-.995+j*.267
            lathe(k,x,y,[(z-.066,.069,'bronze'),(z+.058,.069,'bronze'),
                         (z+.117,.042,'millscale')],8)


def carve(k):
    gantry(k)
    stack(k)
    winding(k)
    stream(k)
