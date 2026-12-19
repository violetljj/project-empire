"""The Oath of the Strait.

The route to the high seat runs between two weather-beaten ship stems,
up the long stair and through three interlocking timber roofs. The lower
walks are almost open to the sea. The lantern is the only enclosed crown.
"""
from math import sin
from bastion_battery import Front, battery
from citadel_fjell import shield
from keep_stone import courses, oblong, rake
from marvel_crowns import ensign
from nordic_viking_keel import _beast


def ridge(k,x,y,z,length,span,rise,lift,*,north=False,head=0.,tail=False,
          tile='coal',coarse=False):
    """Rising keel, curved flanks and fixed wind boards. The rolled trim runs
    continuously over each course so the roof reads as one weighted surface.
    """
    def at(u,v,h):
        return (x-v,y+u,h) if north else (x+u,y+v,h)
    def pt(u,t):
        a=abs(t)
        return at(length*.5*u*(.87+.13*a),span*.5*t*(1-.049*u*u),
                  z+rise*(1-a)*(1-.31*a)+lift*u*u*(1-.551*a))
    n=2 if coarse else 4
    steps=2 if coarse else 3
    size=.112 if length>3.6 else .089
    for j in range(n):
        a,b=j*2/n-1,(j+1)*2/n-1
        for s in (-1,1):
            for i in range(steps):
                p,q=i*s/steps,(i+1)*s/steps
                k.sheet([pt(a,p),pt(b,p),pt(b,q),pt(a,q)],tile)
            k.beam(pt(a,s),pt(b,s),size*1.27,size,'oak')
        k.beam(pt(a,0.),pt(b,0.),size*1.28,size*1.51,'oak' if coarse else 'cut')
    for end in (-1,1):
        root=at(end*.443*length,0.,z-.052)
        peak=pt(end,0.)
        for s in (-1,1):
            for j in range(steps):
                p,q=pt(end,s*j/steps),pt(end,s*(j+1)/steps)
                k.sheet([root,p,q],'tar' if j%2==0 else 'oak')
                k.beam(p,q,size,size*1.122,'cut')
            k.beam(root,pt(end,s),size,size*.916,'oak')
            if not coarse:
                k.beam(root,pt(end,.56*s),size*.773,size*.815,'cut')
        k.beam(root,peak,size*.882,size*1.06,'oak')
        if head and (end<0 or tail):
            _beast(k,at,end*.434*length,z+rise+lift+.052,end,head,end<0)
    if not coarse:
        # Interlocked lap on the forward gable, mortised into the kingpost.
        def socket(v,t):
            return at(-length*.442-.047,span*v,z+(rise+lift)*t)
        for s in (-1,1):
            k.beam(socket(0.,.227),socket(s*.104,.469),.054,.063,'cut')
            k.beam(socket(s*.104,.469),socket(0.,.754),.054,.063,'cut')


def stone(k):
    # The retaining wall opens round the head of the stair. A cut corner at
    # each end of the north wall leaves its diagonal struts room to land.
    plan=[(-1.16,-1.246),(1.16,-1.246),(1.61,-.89),(2.429,-.848),
          (2.971,-.297),(3.164,1.108),(2.946,2.64),(2.346,3.154),
          (.891,3.303),(-1.457,3.249),(-2.709,2.796),(-3.147,1.91),
          (-3.211,.449),(-2.721,-.682),(-1.763,-.93)]
    edge=battery(k,plan,[(.017,1.,None),(.249,.977,'stone'),(.337,.963,'sill'),
                         (.847,.931,'stone'),(.929,.949,'quarry'),
                         (1.013,.942,'stone')],[0]*len(plan))
    for i,f in enumerate(edge):
        if i in (0,1,2,3,12,13,14):
            continue
        for j in (-1,1):
            u=j*f.length*.244
            k.beam(f(u,.141,.092),f(u,-.019,.929),.297,.286,'sill')
            f.bar(k,u,.004,.907,.344,.325,.129,'quarry')
    base=oblong(.0,.977,2.306,1.801,.194)
    courses(k,base,[(.997,.12,None),(1.168,.101,'stone'),(1.264,.051,'quarry'),
                    (1.386,.063,'tar')],top=True)


def wing(k,s):
    """Two low, roofed shield walks defining the negative space of the stair."""
    x,y=s*2.458,-1.558
    sill=oblong(x,y,.602,1.273,.145)
    courses(k,sill,[(.017,.139,None),(.168,.109,'sill'),(.617,.026,'stone'),
                    (.698,.056,'quarry'),(.821,.049,'tar')],top=True)
    for t in (-1,1):
        k.box((x+t*.496,y,1.016),(.128,2.623,.457),'oak')
        k.box((x+t*.497,y,1.274),(.162,2.701,.088),'cut')
        for j in range(4):
            v=y+(j-1.5)*.775
            k.beam((x+t*.557,v,.708),(x+t*.469,v,1.912),.145,.128,'tar')
            if t==s:
                k.beam((x+t*.473,v,1.473),(x+t*.463,v+.273,1.798),.082,.094,'cut')
    k.box((x,y-.995,1.876),(1.222,.171,.151),'oak')
    k.box((x,y-1.173,1.014),(1.162,.181,.433),'oak')
    ridge(k,x,y,1.836,3.124,1.589,.702,.186,north=True,tile='moss_tile',coarse=True)
    f=Front((x-.587,y-1.274),(x+.587,y-1.274))
    for i in (-1,1):
        shield(k,f,i*.28,.009,1.061,.238,'team' if s==i else 'madder')
    outer=Front((x+s*.574,y-s*1.196),(x+s*.574,y+s*1.196))
    for j in (-1,0,1):
        shield(k,outer,j*.789,.021,1.074,.237,'madder' if j==0 else 'team')


def hall(k,x,y,w,d,z,h,*,high=False):
    """Tapered outboard legs carry the projecting eaves. The upper bays
    leave the dark gallery visible between the braces.
    """
    k.box((x,y,z+h*.477),(w-.127,d-.122,h*.933),'shade')
    k.box((x,y,z+h*.191),(w,d,h*.382),'oak')
    k.box((x,y,z+h*.382),(w+.092,d+.092,h*.063),'cut')
    k.box((x,y,z+h-.088),(w+.241,d+.247,.228),'tar')
    k.box((x,y,z+.037),(w+.211,d+.216,.137),'cut')
    corners=[(x+w*u*.5,y+d*v*.5) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for i,(a,b) in enumerate(zip(corners,corners[1:]+corners[:1])):
        f=Front(a,b)
        n=3 if high else 4
        for j in range(n):
            u=f.length*(j/n-.5)
            k.beam(f(u,.088 if high else .207,z-.097),f(u,-.016,z+h),.163,.159,'tar')
            k.beam(f(u,.023,z+.617*h),f(u+.241,.025,z+h-.144),.096,.095,'oak')


def upper(k):
    x,y=0.,1.056
    hall(k,x,y,4.412,3.214,1.381,1.632)
    ridge(k,x,y,2.998,5.876,4.058,1.279,.288,head=1.196,tail=True)
    # Let the crossing break through the first roof as a dark, braced gallery.
    hall(k,x,y,3.233,2.371,3.874,1.028,high=True)
    ridge(k,x,y,4.87,4.524,3.232,.861,.243,head=.941,tail=True,tile='slate')
    hall(k,x,y,1.938,1.813,5.553,.64,high=True)
    ridge(k,x,y,6.17,2.692,2.651,1.093,.169,north=True,head=.866,tail=True)
    ensign(k,'nordic_viking',(-2.156,1.057,5.378),.873,.971,(0.,-1.))
    ensign(k,'nordic_viking',(2.153,1.057,5.373),.874,.965,(0.,1.))
    ensign(k,'nordic_viking',(0.,2.447,4.767),.796,.882,(-1.,0.))
    for s in (-1,1):
        f=Front((s*2.373,1.056-s*1.623),(s*2.373,1.056+s*1.623))
        for j in range(4):
            shield(k,f,(j-1.5)*.786,.003,1.943,.282,'team' if j%2==0 else 'madder')
        k.beam((s*2.358,-.441,1.737),(s*2.358,2.54,1.737),.117,.129,'cut')
    # Split brace over the high seat; each arm ends in the high lintel.
    for s in (-1,1):
        k.beam((s*.726,.111,5.635),(s*.241,.111,6.097),.086,.107,'oak')


def porch(k):
    k.box((0.,-.818,1.181),(2.337,.963,.811),'stone')
    k.box((0.,-.799,1.527),(2.414,1.044,.166),'cut')
    k.box((0.,-.691,2.364),(2.042,.672,1.644),'tar')
    k.door(.0,-1.051,1.589,1.326,1.422)
    for u in (-.466,0.,.466):
        k.box((u,-1.128,2.241),(.067,.073,1.232),'tar')
    for s in (-1,1):
        k.box((s*.117,-1.151,2.111),(.088,.084,.169),'cut')
    for s in (-1,1):
        k.box((s*.887,-1.095,2.384),(.178,.229,1.562),'oak')
        k.beam((s*.908,-1.208,2.338),(s*.335,-1.234,3.116),.099,.115,'cut')
        k.beam((s*1.213,-1.292,3.092),(-s*.164,-1.388,4.526),.148,.144,'oak')
        ensign(k,'nordic_viking',(s*1.509,-.741,2.88),.659,1.341)
    k.box((0.,-1.135,3.121),(2.547,.281,.231),'cut')
    ridge(k,0.,-.417,3.182,2.312,2.767,1.072,.169,north=True,head=1.031)
    shield(k,Front((-1.,-1.582),(1.,-1.582)),0.,.021,3.182,.366,'team')


def stair(k):
    rake(k,0.,-3.461,1.783,2.302,1.521,13,'stone','quarry')
    for s in (-1,1):
        u=1.124*s
        k.beam((u,-3.397,.191),(u,-1.047,1.769),.233,.174,'tar')
        k.beam((u,-3.353,.773),(u,-1.066,2.279),.134,.135,'cut')
        for j in range(5):
            t=j/4
            k.box((u,-3.28+2.176*t,.591+1.434*t),(.144,.147,.739),'oak')
        # The two carved stems are the first and last objects a procession
        # sees. Their silhouette must clear the eaves of the side walks.
        k.beam((u,-2.747,.591),(u,-3.048,1.209),.227,.216,'oak')
        k.beam((u,-3.048,1.171),(u,-2.983,1.428),.183,.178,'cut')
        def at(a,b,h):
            return u-b,a,h
        _beast(k,at,-2.998,1.371,-1,1.167,True)


def saga(k):
    stone(k)
    wing(k,-1)
    wing(k,1)
    upper(k)
    porch(k)
    stair(k)
