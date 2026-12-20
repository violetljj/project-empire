"""The open court of the ward bell. Negative Y faces the raised causeway."""
from math import sin, cos, pi, tau
from ford_botany import card

X = -1.5
Y = .77
SIDES = (-1,1)


def arch(k,x,y,w,central,front):
    # Slightly stilted side bays; the central arch stands above the rest.
    spring = .96 if central else .78
    top = 1.81 if central else 1.416
    rx,rz = w*.5-.108, top-spring-.179
    def p(a,d,b):
        return x+(rx+d)*cos(a), y+b, spring+(rz+d)*sin(a)
    for j in range(9):
        a,b = j*pi/9,(j+1)*pi/9
        l,r = p(b,0,.11),p(a,0,.11)
        k.extrude([l,r,(r[0],r[1],top),(l[0],l[1],top)],(0,-.22,0),'stone')
        # The back row reads in silhouette; only the front gets a cut stone hood.
        if front:
            radius = .157 if j==4 else .116
            k.extrude([p(a+.006,radius,-.09),p(b-.006,radius,-.09),
                       p(b-.006,-.018,-.09),p(a+.006,-.018,-.09)],
                      (0,-.102 if j==4 else -.068,0),'chalk' if j%3 else 'lime')


def shoulder(k,x,side,grand):
    for y in (-.066,1.603):
        k.box((x,y,.419),(.239,.331,.838),'stone')
        k.box((x,y,.111),(.339,.424,.222),'stone')
        k.box((x,y,.237),(.289,.39,.076),'chalk')
        k.box((x,y,.774),(.299,.38,.093),'chalk')
        k.box((x,y,1.101),(.224,.229,.614),'stone')
        k.box((x,y,1.549),(.133,.188,.458),'oak')
        for t in SIDES:
            if t==side:
                continue
            k.beam((x,y,1.44),(x+t*.28,y,1.712),.081,.093,'cut')
    k.box((x,Y,1.451),(.129,2.023,.107),'tar')
    if grand:
        k.box((x,Y,1.687),(.139,2.183,.087),'oak')
        for y in (-.076,1.608):
            k.beam((x,y,.335),(x,y+(.409 if y<0 else -.409),1.403),.145,.157,'stone')


def pennant(k,x,z,drop):
    k.box((x,-.347,z),(.421,.057,.057),'gold')
    k.box((x,-.236,z),(.06,.228,.07),'tar')
    def p(i,h):
        return (x+(i-2)*.072,-.36-.034*sin(2.1*i)-h*.055,z-h)
    for i in range(4):
        a,b = [drop-.076*abs(j-2) for j in (i,i+1)]
        for c,d,e,f,key in ((0,0,a,b,'bluecloth'),(a,b,a+.052,b+.052,'gold')):
            panel = [p(i,c),p(i,e),p(i+1,f),p(i+1,d)]
            k.panel(panel,key)
            k.panel(panel[::-1],key)


def canopy(k,x,y,width,depth,z,sag,fall,tower):
    # Cambered ridge, eased tails and shadowed oak soffits.
    def p(u,v,h=0.):
        camber = sag*u*u*(1-.72*abs(v))
        return x+u*width, y+v*depth, z+camber-fall*(1-(1-abs(v))**1.58)+h
    for i in range(6):
        a,b = i/3-1,(i+1)/3-1
        k.beam(p(a,0),p(b,0),.102,.091,'cut')
        k.beam(p(a,0,.046),p(b,0,.046),.088,.03,'gold')
        for s in SIDES:
            m,n = (a,b) if s>0 else (b,a)
            for j in range(5):
                v,w = s*j/5,s*(j+1)/5
                k.panel([p(m,v),p(n,v),p(n,w,.014),p(m,w,.014)],'moss_tile')
                k.panel([p(m,w,.014),p(n,w,.014),p(n,w,-.011),p(m,w,-.011)],'tar')
                k.panel([p(n,v,-.048),p(m,v,-.048),p(m,w,-.048),p(n,w,-.048)],'oak')
                if i in (0,5):
                    u = -1 if i==0 else 1
                    k.beam(p(u,v,-.02),p(u,w,-.02),.086,.098,'cut')
            k.beam(p(a,s,-.027),p(b,s,-.027),.061,.077,'gold' if tower else 'cut')
            k.beam(p(a,s*.62,-.095),p(a,s,-.075),.063,.059,'tar')
    for s in SIDES:
        k.box(p(s,0,.102),(.087,.109,.219),'gold')
        k.box(p(s,0,.183),(.126,.139,.053),'cut')


def wing(k,s,grand):
    n = 3 if grand else 2
    width = 2.43/n
    anchor = X+s*.724
    for i in range(n):
        x = anchor+s*width*(i+.5)
        arch(k,x,-.066,width,False,True)
        arch(k,x,1.603,width,False,False)
        u = anchor+s*width*(i+1)
        shoulder(k,u,s if i==n-1 else 0,grand)
        if i==n-1 or (grand and i==0):
            pennant(k,u,1.652,1.04)
        for y in (-.066,1.603):
            k.box((x,y,1.421),(width,.247,.091),'oak')
            k.box((x,y,1.724),(width,.194,.117),'oak')
            k.box((x,y,1.49),(width,.185,.044),'gold' if grand else 'cut')
            k.beam((x-s*width*.5,y,1.43),(x-s*(width*.5-.259),y,1.702),.085,.093,'cut')
        # A table, baskets and greenery are tucked under the gallery.
        if i==1:
            k.box((x,.675,.194),(.69,.442,.388),'oak')
            k.box((x,.675,.391),(.762,.48,.059),'cut')
            for j in range(3):
                card(k,(x-.243+j*.231,.634,.405),.428,.36,.33*j,7)
    k.box((anchor+s*1.215,Y,1.77),(2.43,1.72,.135),'tar')
    u = anchor+s*2.447
    k.box((u,Y,1.651),(.091,1.686,.336),'lime')
    # Gable closes above the open end, not across the aisle.
    end = [(u,Y-.917,1.791),(u,Y+.917,1.791),(u,Y,2.597)]
    k.extrude(end if s>0 else end[::-1],(.072*s,0,0),'honey')
    for t in SIDES:
        k.beam((u+.092*s,Y,2.617),(u+.092*s,Y+t*.97,1.789),.108,.121,'oak')
    k.box((u+.079*s,Y,2.151),(.129,.1,.817),'oak')
    canopy(k,anchor+1.22*s,Y,1.48,1.203,2.486,.19,.621,False)


def bell(k):
    # Turned bronze: the flared sound bow is hollow beneath the lip.
    # Hang the mouth near the street face so the high camera clears the eave.
    y = -.035
    profile = [(.04,2.992),(.386,2.817),(.46,2.714),(.492,2.734),
               (.494,2.773),(.425,2.816),(.373,2.879),(.381,2.903),
               (.368,2.919),(.28,3.269),(.29,3.304),(.27,3.353),
               (.177,3.391),(.035,3.412)]
    def p(j,rz):
        r,z=rz
        return X+r*cos(tau*j/20),y+r*sin(tau*j/20),z
    for i,(a,b) in enumerate(zip(profile,profile[1:])):
        key = 'shade' if i<2 else 'cut' if i in (4,7,10) else 'gold'
        for j in range(20):
            k.panel([p(j,a),p(j+1,a),p(j+1,b),p(j,b)],key)
    k.box((X,y,2.803),(.067,.067,.408),'tar')
    k.beam((X,y,2.555),(X,y,2.701),.138,.138,'gold',True)
    k.box((X,y,3.451),(.127,.127,.132),'tar')
    k.box((X,y,3.537),(1.467,.16,.139),'oxblood')
    for s in SIDES:
        k.box((X+s*.647,y,3.536),(.163,.203,.184),'gold')


def tower(k,grand):
    for y in (-.179,1.603):
        arch(k,X,y,1.448,True,y<0)
    k.box((X,.71,1.826),(1.798,2.155,.15),'stone')
    k.box((X,.71,1.928),(1.805,2.162,.071),'chalk')
    for s in SIDES:
        x = X+.724*s
        for y in (-.179,1.603):
            k.box((x,y,.482),(.301,.379,.964),'stone')
            k.box((x,y,.138),(.397,.481,.276),'stone')
            k.box((x,y,.937),(.391,.479,.109),'chalk')
            k.box((x,y,1.382),(.333,.377,.771),'stone')
        k.box((x,.71,1.642),(.259,2.053,.29),'stone')
        k.box((x,.71,2.036),(.251,1.776,.178),'oak')
        for j in range(6):
            k.box((x,.017+j*.269,2.237),(.067,.059,.292),'cut')
        k.box((x,.71,2.399),(.142,1.77,.089),'oak')
        for t in SIDES:
            y = .625+.793*t
            k.box((x,y,2.069),(.359,.356,.347),'chalk')
            throat = (x-s*.082,y-.047*t,2.71)
            k.beam((x,y,2.19),throat,.187,.196,'oak',True)
            k.beam(throat,(x,y,3.694),.175,.193,'oak',True)
            k.box(throat,(.243,.239,.091),'gold')
            k.box((x,y,3.568),(.256,.256,.102),'cut')
            for h,tip in ((2.169,2.461),(3.147,3.628)):
                k.beam((x-s*.029,y,h),(x-s*.338,y,tip),.093,.095,'cut')
                k.beam((x,y,h),(x,y-t*.358,tip),.092,.11,'cut')
            if grand:
                k.beam((x+.135*s,y,2.226),throat,.079,.087,'gold')
        for h in (2.44,3.674):
            k.box((X,.625+.793*s,h),(1.652,.174,.127),'oak')
            k.box((x,.625,h),(.162,1.826,.127),'oak')
        k.box((x,.625,3.589),(.17,1.697,.094),'tar')
        k.box((X,.625+.807*s,2.493),(1.666,.178,.026),'gold')
    for i in range(7):
        k.box((X+(i-3)*.159,-.186,2.169),(.051,.064,.434),'cut')
    bell(k)
    canopy(k,X,.625,1.102,1.156,4.062,.177,.351,True)


def booth(k,x,y,w,h,key):
    # Open, pegged trestles; cloth pulled to a high central finial.
    for s in SIDES:
        for t in SIDES:
            a,b = x+s*w*.446, y+t*.437
            k.box((a,b,.505*h),(.063,.063,1.01*h),'oak')
            k.box((a,b,h+.047),(.083,.083,.071),'gold')
            k.beam((a,b,h-.242),(a-s*.177,b,h-.061),.043,.047,'cut')
        k.box((x+s*w*.446,y,h-.052),(.061,.956,.06),'oak')
        k.box((x,y+s*.437,h-.052),(w,.057,.061),'oak')
    k.box((x,y-.256,.225),(.86*w,.378,.45),'oak')
    k.box((x,y-.256,.456),(.94*w,.417,.064),'cut')
    for j in range(3):
        u=x+(j-1)*w*.274
        k.box((u,y-.276,.522),(.255*w,.269,.073),'tar')
        for i in range(2):
            card(k,(u+.04*i,y-.29,.545),.437,.334,.4*i,6+(j%2))
    k.box((x,y,h+.143),(.048,.048,.401),'cut')
    k.box((x,y,h+.363),(.074,.074,.067),'gold')
    k.box((x,y,h-.032),(w,.051,.064),'cut')
    def edge(a,b,t):
        return x+w*.517*a*t,y+.502*b*t,h+.312*(1-t)**2-.07*(1-abs(a*b))*t
    for s in SIDES:
        for j in range(4):
            v=j*.5-1
            for a,b in (((s,s*v),(s,s*(v+.5))),((-s*v,s),(-s*(v+.5),s))):
                u,l=edge(*a,1),edge(*b,1)
                r,q=edge(*a,.55),edge(*b,.55)
                for panel,mat in (([r,q,(x,y,h+.312)],key),([u,l,q,r],key),
                                  ([u[:2]+(u[2]-.067,),l[:2]+(l[2]-.067,),l,u],'cut')):
                    k.panel(panel,mat)
                    k.panel(panel[::-1],mat)


def steps(k):
    """Rough ashlar plinth and a broad fan of steps under the bell."""
    k.box((X,.689,-.194),(6.52,2.46,.505),'stone')
    k.box((X,.684,-.031),(6.644,2.56,.118),'chalk')
    for i in range(17):
        k.box((X+(i-8)*.375,-.552,-.258),(.363,.108,.237),'lime' if i%3 else 'stone')
    for i in range(5):
        y=-.636-.156*i
        h=(5-i)*.088
        k.box((X,y,-.446+h*.5),(2.178+.124*i,.194,h),'lime' if i%2 else 'chalk')
    for s in SIDES:
        k.beam((X+1.143*s,-.514,.101),(X+1.443*s,-1.366,-.283),.169,.192,'chalk')
        k.box((X+1.444*s,-1.354,-.26),(.242,.209,.374),'stone')
        k.box((X+1.444*s,-1.354,-.078),(.251,.228,.089),'lime')
        k.box((X+1.128*s,-.497,.111),(.198,.208,.342),'stone')
        k.box((X+1.128*s,-.497,.318),(.216,.212,.108),'gold')
    for j in range(3):
        x=.753+j*.394
        k.box((x,-.14,.149+.15*j),(.391,.828,.304+.3*j),'stone')
        k.box((x,-.14,.316+.3*j),(.398,.843,.043),'chalk')


def build(k,grand:bool):
    tower(k,grand)
    if grand:
        k.verts[:]=[(x,y,z+max(0.,z-1.8)*.224) for x,y,z in k.verts]
    for s in SIDES:
        wing(k,s,grand)
    # Move the gallery, not the stalls below it.
    lift=.446 if grand else .245
    k.verts[:]=[(x,y,z+lift) for x,y,z in k.verts]
    first=len(k.verts)
    steps(k)
    k.verts[first:]=[(x,y,z*lift/.446+lift) for x,y,z in k.verts[first:]]
    booth(k,2.677,.961,1.334,1.201,'linen')
    booth(k,4.213,.523,1.274,1.089,'linen')
    if grand:
        booth(k,3.128,-.916,1.295,1.126,'linen')
