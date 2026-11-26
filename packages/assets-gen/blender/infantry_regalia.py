"""Hand props, regalia and heraldic silhouettes of the six display miniatures."""

from math import cos, pi, sin, tau

from mathutils import Vector

from infantry_costumes import BOW, CAT, GUARD, MONK, OPEN, SKIRM, WOLF, disk, facet, feather


def scroll_staff(b,hand):
    x,y,_=hand
    b.rod((x,y+.020,.128),(x,y-.030,.776),.013,.012,"wood",6)
    b.jewel((x,y-.030,.775),(.032,.029,.037),"gold")
    b.jewel((x,y-.048,.775),(.020,.018,.024),"jade")
    # Open curlicue frames the negative space above the monk's hood.
    points=[(0,.787),(-.029,.811),(-.038,.844),(-.023,.871),(.005,.878),
            (.026,.870),(.030,.847),(.015,.837),(.003,.845)]
    for a,c in zip(points,points[1:]):
        b.rod((x+a[0],y-.028,a[1]),(x+c[0],y-.028,c[1]),.009,.008,"gold",5,OPEN)
    b.jewel((x+.005,y-.029,.847),(.012,.013,.014),"jade")


def open_book(b,hand):
    x,y,z=hand
    for s in (-1,1):
        w=.059
        spine=[(x,y-.065,z+.012),(x,y+.053,z+.061)]
        outside=[(x+s*w,y-.059,z+.029),(x+s*w,y+.055,z+.079)]
        corners=[spine[0],outside[0],outside[1],spine[1]]
        b.plate(corners,(0,.003,.014),"hide")
        facet(b,[(xx,yy-.004,zz+.012) for xx,yy,zz in corners],"leaf")
    facet(b,[(x+.017,y-.064,z+.022),(x+.027,y-.061,z+.025),
             (x+.029,y-.097,z-.003),(x+.018,y-.092,z-.002)],"madder")


def ceremonial_axe(b,hand):
    x,y,z=hand
    # The scalloped silver crescents have a thick gold socket and a raised facet.
    base=Vector((x+.039,y+.035,z-.110))
    top=Vector((x-.066,y-.044,z+.285))
    b.rod(base,top,.017,.016,"wood",7)
    b.jewel(base,(.024,.024,.020),"gold")
    for s in (-1,1):
        sign=s
        profile=[(0,-.021),(.045,-.007),(.093,-.047),(.110,-.061),
                 (.103,.000),(.079,.055),(.052,.077),(.048,.045),(0,.020)]
        contour=[top+Vector((sign*u,-.012,v)) for u,v in profile]
        b.plate(contour,(0,.020,0),"silver")
        facet(b,[top+Vector((sign*u,-.027,v)) for u,v in
                 [(0,-.011),(.042,.001),(.079,-.020),(.075,.017),(.052,.052),(.045,.028),(0,.012)]],"bronze")
    b.jewel(top,(.031,.028,.035),"gold")


def painted_club(b,hand):
    x,y,z=hand
    top=Vector((x-.066,y-.178,z-.205))
    bottom=Vector(hand)+Vector((.028,.049,.066))
    axis=(top-bottom).normalized()
    edge=Vector((1,0,0))
    edge=(edge-axis*axis.dot(edge)).normalized()
    shoulder=bottom.lerp(top,.32)
    outline=[shoulder-edge*.026,shoulder+edge*.026,top+edge*.041+axis*.015,
             top+axis*.039,top-edge*.038+axis*.016]
    b.rod(bottom,shoulder,.014,.017,"hide",5,(True,False))
    b.plate(outline,(0,.017,0),"wood")
    for side in (-1,1):
        for i in range(4):
            p=shoulder.lerp(top,(i+.5)/4)
            w=.029+.009*i/3
            corners=[p+edge*(side*w)-axis*.024,p+edge*(side*(w+.017))-axis*.012,
                     p+edge*(side*(w+.020))+axis*.020,p+edge*(side*w)+axis*.022]
            peak=p+edge*(side*(w+.006))+Vector((0,-.010,0))
            b.solid(corners+[peak],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],"obsidian")


def jacquard_shield(b,hand,jaguar):
    x,y,z=hand
    c=(x+.031,y-.034,z-.002)
    disk(b,c,.115 if jaguar else .129,.28,"sun" if jaguar else "roundel",10 if jaguar else 14)
    if jaguar:
        for i in range(14):
            a=tau*i/14
            rx,rz=cos(a),sin(a)
            start=(c[0]+.087*rx,c[1]+.028*rx,c[2]+.087*rz)
            tip=(c[0]+.160*rx,c[1]+.036*rx-.008,c[2]+.160*rz)
            color="team" if i in (0,1,7,8) else "quill" if i%4<2 else "plume"
            feather(b,start,tip,.029,color,(-rz,0,rx))
    else:
        # Split heraldic sectors leave timber and the painted rosette visible.
        for i in (1,4,7,10):
            a=i*tau/12
            out=[]
            for t,r in ((a-.16,.116),(a+.12,.116),(a+.26,.089),(a-.07,.093)):
                u,v=cos(t)*r,sin(t)*r
                out.append((c[0]+u,c[1]+.28*u-.024,c[2]+v))
            facet(b,out,"team")


def crosspiece(b,hand):
    # The miniature reads through the curved front silhouette and a raised
    # lacquered box, painted as a single ornamental piece.
    p=Vector(hand)
    d=Vector((.96,.13,.13)).normalized()
    s=Vector((.13,-.96,0)).normalized()
    up=Vector((0,0,1))
    front=p+d*.285
    b.rod(p-d*.095,front,.026,.027,"wood",6)
    for a,c in [(-.04,.132),(.140,.161)]:
        start=p+d*a+up*.018
        end=p+d*c+up*.018
        corners=[start-s*.027,start+s*.027,end+s*.027,end-s*.027]
        b.plate(corners,(0,0,.066),"wood")
        facet(b,[pt+up*.034 for pt in corners],"bronze")
    arc=[front+s*.118-d*.051,front+s*.079-d*.014,front,front-s*.080-d*.014,front-s*.122-d*.048]
    for a,c in zip(arc,arc[1:]):
        b.rod(a,c,.009,.010,"bronze",4,OPEN)
    b.rod(arc[0],arc[-1],.0025,.0025,"linen",3,OPEN)


def bronze_prop(b,hand):
    p=Vector(hand)
    d=Vector((.96,.13,.14)).normalized()
    b.rod(p-d*.072,p+d*.081,.025,.029,"wood",6)
    for a,c,r0,r1 in [(.06,.11,.043,.038),(.11,.16,.039,.036),
                       (.16,.27,.036,.043),(.27,.285,.047,.047)]:
        b.rod(p+d*a,p+d*c,r0,r1,"gold" if a in {.06,.27} else "bronze",8,(False,True))
    b.rod(p+d*.282,p+d*.286,.031,.031,"pitch",8,(False,True))


def regalia(mesh,kind,hands):
    right,left = mesh.brush("Fore.R"),mesh.brush("Fore.L")
    if kind==MONK:
        scroll_staff(right,hands[0])
        open_book(left,hands[1])
    elif kind==SKIRM:
        hand=Vector(hands[0])
        mesh.bone("Javelin",hand,"Fore.R")
        j=mesh.brush("Javelin")
        d=Vector((-.24,-.84,.48)).normalized()
        j.rod(hand-d*.245,hand+d*.289,.009,.008,"wood",5)
        j.rod(hand+d*.282,hand+d*.310,.012,.012,"gold",5)
        base=hand+d*.303
        j.rod(base,base+d*.060,.018,.001,"silver",4)
        jacquard_shield(left,hands[1],False)
    elif kind==WOLF:
        ceremonial_axe(right,hands[0])
    elif kind==CAT:
        painted_club(right,hands[0])
        jacquard_shield(left,hands[1],True)
    elif kind==BOW:
        crosspiece(right,hands[0])
    else:
        bronze_prop(right,hands[0])
