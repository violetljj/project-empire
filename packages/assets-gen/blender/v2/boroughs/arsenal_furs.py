"""A traveling armory on four wheels and a salt-side longhouse with a shot porch."""
from math import pi, sin, cos
from arsenal_works import arms, chocks, delivery_tag, gate, mark, powder
from bastion_battery import Front
from bastion_standards import standard
from keep_stone import courses, oblong, rake
from nordic_viking_keel import keel
from steppe_nomad import _tug, _wheel


def travelling_cover(k):
    """A hide over five bowed withies; scallop the selvedges and lash down each bay."""
    n=14
    def cover(i,j):
        a=i*pi/n
        dip=sin(j*pi/2)**2
        return ((1.225-.044*dip)*cos(a),-.517+.233*j,
                1.451+1.024*sin(a)**1.34-.072*dip+.064*((j-4)/4)**2)
    for j in range(8):
        for i in range(n):
            k.sheet([cover(i,j),cover(i,j+1),cover(i+1,j+1),cover(i+1,j)],
                    'indigo' if i in (1,12) else 'felt')
    for j in (0,2,4,6,8):
        for i in range(n):
            a,b=cover(i,j),cover(i+1,j)
            k.beam(a,b,.044,.052,'cut' if j in (0,8) else 'oak')
        for s in (-1,1):
            x,y,z=cover(0 if s>0 else n,j)
            k.beam((x,y,z),(s*1.074,.347+.791*(j/4-1.),.695),.036,.042,'reed')
    for i in (0,n):
        for j in range(0,8,2):
            for t in (j,j+1):
                a,b=cover(i,t),cover(i,t+1)
                c,d=.115+.098*(t%2),.212-.098*(t%2)
                k.sheet([a,(*a[:2],a[2]-c),(*b[:2],b[2]-d),b],'oxblood')
                k.beam((*a[:2],a[2]-c),(*b[:2],b[2]-d),.026,.038,'honey')
    # Two stretched fabric ends with a separate rim. Use the same bow as the canvas.
    for j,out in ((0,1),(8,-1)):
        edge=[(x,y+out*.084,z-.026) for x,y,z in (cover(i,j) for i in range(n+1))]
        k.sheet(edge,'felt')
        for i in range(n):
            k.beam(edge[i],edge[i+1],.067,.068,'oxblood')
        k.box((0.,edge[0][1],1.532),(2.304,.126,.113),'cut')
        for s in (-1,1):
            k.beam((s*.853,edge[0][1],1.541),(0.,edge[0][1]-.042*out,2.364),
                   .082,.079,'oak')
            k.beam((s*.895,edge[0][1],1.552),(s*.889,edge[0][1],1.971),
                   .083,.081,'tar')
    _tug(k,-.105,.418,2.493,.936)


def caravan(k):
    for v in (-.058,.883):
        k.box((0.,v,.434),(2.465,.143,.144),'tar')
        for s in (-1,1):
            _wheel(k,1.193*s,v,.381)
            k.box((s*.931,v,.533),(.166,.305,.248),'oak')
    k.box((0.,.421,.617),(2.21,1.581,.114),'tar')
    k.box((0.,.421,.702),(2.242,1.596,.073),'cut')
    k.box((0.,.421,1.092),(2.081,1.509,.749),'oak')
    k.box((0.,1.204,1.209),(2.121,.105,.094),'tar')
    for j in (-1,0,1):
        k.box((j*.681,1.193,1.076),(.116,.126,.74),'cut')
    delivery_tag(k,Front((1.,1.267),(-1.,1.267)),1.452,.62,.657)
    for s in (-1,1):
        for t in (-1,1):
            k.box((s*1.032,.421+t*.757,1.072),(.126,.117,.858),'tar')
        for h in (.797,1.318,1.439):
            k.box((s*1.039,.421,h),(.093,1.578,.059),'cut')
        for j in range(4):
            y=-.318+j*.374
            k.beam((s*1.059,y,.821),(s*1.059,y+.371,1.295),.05,.057,'tar')
            k.beam((s*1.067,y,1.295),(s*1.067,y+.371,.821),.047,.054,'cut')
        standard(k,'steppe_nomad',(.791*s,-.449,1.457),.397,.639)
    gate(k,0.,-.351,.727,.818,.804,iron='tar')
    rake(k,0.,-1.331,.715,.918,.683,7,'oak','cut')
    travelling_cover(k)
    mark(k,0.,-.543,1.888,1.123,'indigo')
    chocks(k,Front((-1.313,-.734),(-.578,-.987)))
    arms(k,Front((.511,-1.019),(1.319,-.806)),n=4,pitch=.161)


def timber_ends(k,x,y):
    """Horizontal lapped cladding, diagonally braced posts and long side runners."""
    half=.741
    for s in (-1,1):
        for i in range(4):
            t=y+(i-1.5)*.492
            k.beam((x+s*.927,t,.116),(x+s*half,t,1.462),.102,.139,'tar')
            k.beam((x+s*half,t,1.118),(x+s*.939,t,1.548),.094,.096,'oak')
            k.box((x+s*.834,t,.647),(.167,.163,.071),'cut')
        for j in range(7):
            k.box((x+s*.722,y,.396+.159*j),(.083,1.489,.149),'oak' if j%3 else 'tar')
        k.box((x+s*.758,y,1.443),(.163,1.687,.132),'cut')
        k.box((x+s*.773,y,.476),(.107,1.677,.091),'tar')
        for i in (-1,1):
            k.box((x+s*half,y+i*.735,.861),(.142,.161,1.269),'tar')
            k.beam((x+s*half,y+i*.762,1.061),(x+s*.397,y+i*.762,1.486),.077,.081,'oak')
    for j in range(3):
        k.box((x+.445*(j-1),y+.748,.886),(.093,.115,1.145),'oak')
    delivery_tag(k,Front((x+.5,y+.845),(x-.5,y+.845)),1.425,.478,.751)


def shipyard(k):
    x,y=-.207,.413
    base=oblong(x,y,.797,.821,.109)
    courses(k,base,[(.012,.128,None),(.13,.109,'stone'),(.279,.029,'stone'),
                    (.331,.028,'quarry'),(.386,.044,'tar')],top=True)
    k.box((x,y,.916),(1.437,1.478,1.109),'tar')
    timber_ends(k,x,y)
    k.box((x,y-.773,1.431),(1.594,.174,.142),'oak')
    gate(k,x,y-.761,.364,.831,1.043,'oak',trim='cut')
    rake(k,x,-1.138,.784,.631,.319,4,'stone','quarry')
    keel(k,(x,y,1.498),1.997,2.028,1.027,.117,north=True,beast=.941,
         grass=6,courses=3,boards=6)
    for s in (-1,1):
        k.beam((x+.808*s,-.577,1.416),(x-.174*s,-.577,2.805),.084,.077,'oak')
    k.box((x,-.542,1.618),(1.247,.196,.097),'cut')
    mark(k,x,-.694,1.859,.961,'team')
    standard(k,'nordic_viking',(x-.956,y,1.381),.389,.652,(0.,-1.))
    # The powder porch is set down into the hill, not a scaled second hall.
    k.box((.961,.366,.178),(.757,1.559,.288),'stone')
    for t in (-1,1):
        for a in (.688,1.248):
            k.box((a,.373+t*.697,.809),(.098,.107,1.012),'tar')
            k.beam((a,.374+t*.698,.94),(a,.374+t*.414,1.271),.07,.071,'oak')
    k.box((.977,.949,.766),(.65,.237,.936),'oak')
    k.box((.983,.353,1.27),(.776,1.569,.139),'tar')
    k.roof((.982,.376,1.331),.871,1.701,.411,'moss_tile','oak',hip=.19,axis='y')
    standard(k,'nordic_viking',(.977,-.531,1.277),.493,.638)
    powder(k,Front((.677,.012),(1.321,.012)),.321,r=.132)
    arms(k,Front((.452,-1.016),(1.27,-.813)))
    chocks(k,Front((-1.323,-.843),(-.672,-1.057)),r=.156)
