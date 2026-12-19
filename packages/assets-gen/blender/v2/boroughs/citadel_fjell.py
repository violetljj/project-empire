"""Frostwolf • harbour stronghold. Raised ship's hall, sea gate and shield walk."""
from math import sin, cos, tau
from bastion_battery import battery, Front
from keep_stone import courses, oblong, rake
from nordic_viking_keel import _beast, _interlace

DECK = .689


def shield(k,f,u,out,z,r,mat):
    """A folded rim and a shallow painted bowl catch light as one buckler."""
    def ring(radius,offset):
        return [f(u+r*radius*cos(i*tau/8),out+offset,z+r*radius*sin(i*tau/8))
                for i in range(8)]
    disk=ring(.817,.044)
    k.join(ring(1.,0.),disk,'cut')
    k.panel(disk,mat)
    k.panel(ring(.331,.061),'iron')
    k.panel(ring(.212,.067),'gold')


def keel(k,at,length,width,rise,sweep,beast,*,north=False,grass=False):
    """Broad, rising bands of shingles sharing one weathered tile atlas.

    The two long keels have carved stems and three bent courses. The short
    ridge over the gate has crossed planks rather than a third animal head.
    """
    x,y,z=at
    def pt(u,v,h):
        return (x-v,y+u,h) if north else (x+u,y+v,h)

    def surface(u,t):
        r=abs(t)
        span=length*.5*(.876+.124*r)
        fall=rise*(1-r)*(1-.345*r)
        return pt(u*span,t*width*.5*(1-.044*u*u),z+fall+sweep*u*u*(1-.594*r))

    span=2 if north else 4
    steps=2 if north else 3
    for j in range(span):
        l,r=2*j/span-1,2*(j+1)/span-1
        k.beam(surface(l,0.),surface(r,0.),.096,.113,'oak')
        for s in (-1,1):
            for i in range(steps):
                a,b=s*i/steps,s*(i+1)/steps
                mat='moss_tile' if grass and i==2 and j in (1,2) else 'coal'
                k.sheet([surface(l,a),surface(l,b),surface(r,b),surface(r,a)],mat)
            k.beam(surface(l,s),surface(r,s),.096,.087,'oak')
    for end in (-1,1):
        root=pt(end*.443*length,0.,z-.023)
        for s in (-1,1):
            for i in range(steps):
                a,b=surface(end,s*i/steps),surface(end,s*(i+1)/steps)
                k.sheet([root,a,b],'oak' if i%2 else 'tar')
                k.beam(a,b,.079,.092,'cut')
            k.beam(root,surface(end,s),.081,.098,'oak')
        if end>0:
            k.beam(root,surface(end,0.),.102,.083,'cut')
        if beast:
            _beast(k,pt,end*length*.438,z+rise+sweep+.026,end,beast,end<0)
    _interlace(k,pt,length,width,z,rise,sweep,north)
    if grass:
        k.shrub(*surface(-.381,-.861),.124,'straw')
        k.shrub(*surface(.51,.872),.092)


def shore(k):
    # Retreat into the slope at the sea gate so every stair stays on its lot.
    plan = [(-.559,-1.514),(.559,-1.514),(.638,-2.13),(1.311,-2.008),
            (2.028,-1.446),(2.403,-.496),(2.263,.981),(1.697,1.834),
            (.607,2.213),(-1.274,2.153),(-2.096,1.584),(-2.414,.66),
            (-2.363,-.531),(-1.991,-1.486),(-1.223,-2.071),(-.64,-2.186)]
    faces=battery(k,plan,[(.019,1.,None),(.113,.991,'sill'),(.232,.956,'stone'),
                          (.517,.917,'stone'),(.603,.924,'quarry'),(DECK,.924,'stone')],
                  [0]*len(plan))
    for idx,f in enumerate(faces):
        if idx == 0:
            continue
        # Salt-weathered slabs rammed against the exposed face, propped from
        # outside with tarred timbers. They break up the regular stone ring.
        n=round(f.length/.467)
        for j in range(n):
            t=j*7+idx*13
            u=f.length*((j+.5)/n-.5)
            height=.305+.145*sin(t*1.63)
            f.bar(k,u,.067,.079+height*.5,f.length/n-.012,.096,height,
                  ('stone','sill','quarry','stone')[t%4])
        for h in (.08,.461):
            f.bar(k,0.,-.052,DECK+h,f.length+.012,.147,.122,'tar')
        n=round(f.length/.265)
        for j in range(n):
            u=f.length*((j+.5)/n-.5)
            height=.654+.036*((j+idx)%3)+.026*sin(idx+j*2.39)
            if idx in (1,15):
                height*=.764
            w=f.length/n-.008
            low=[f(u+s*w*.5,d,DECK-.031)
                 for s,d in ((-1,.005),(1,.005),(1,-.108),(-1,-.108))]
            shoulder=[(x,y,DECK+height) for x,y,_ in low]
            k.join(low,shoulder,'oak' if (j+idx)%3 else 'cut')
            peak=f(u+.023,-.052,DECK+height+.15)
            for i in range(4):
                k.panel([shoulder[i-1],shoulder[i],peak],'cut' if i==1 else 'oak')
        if idx in (2,3,4,8,11,12,13,14):
            hooks=max(1,round(f.length/.64))
            for j in range(hooks):
                u=f.length*((j+.5)/hooks-.5)
                shield(k,f,u,.039,DECK+.337,.235,'team' if j%2==0 else 'madder')
        u=-f.length*.5+.033
        k.beam(f(u,.135,.147),f(u,-.037,DECK+.781),.119,.135,'tar')
        f.bar(k,u,.013,DECK+.567,.139,.158,.079,'cut')


def gate(k):
    rake(k,0.,-2.493,.86,1.127,DECK-.043,8,'stone','quarry')
    # Lower ramp once over the sill. Double drum hinges are at the back of
    # the tunnel instead of right at the top of the stair.
    for s in (-1,1):
        x=s*.496
        for y in (-1.893,-1.248):
            k.box((x,y,1.195),(.148,.151,1.358),'tar')
            k.box((x,y,1.54),(.19,.189,.137),'oak')
            k.beam((x,y,1.383),(x*.38,y,1.781),.084,.082,'cut')
        k.beam((s*.798,-2.041,.418),(s*.498,-1.895,1.604),.132,.136,'oak')
        k.box((x,-1.561,1.699),(.203,1.052,.128),'tar')
        # Side walls close the two turns of the gatehouse.
        k.box((x,-1.536,1.18),(.104,.648,.939),'oak')
    k.box((0,-1.24,1.177),(.891,.138,.999),'shade')
    for j in range(-3,4):
        k.box((j*.114,-1.324,1.177),(.108,.043,.962),'tar' if j%2 else 'oak')
    for h in (.881,1.482):
        k.box((0,-1.359,h),(.845,.041,.064),'iron')
    k.box((0,-1.568,1.826),(1.273,.937,.2),'cut')
    for s in (-1,1):
        k.beam((s*.637,-2.014,1.854),(-s*.115,-2.014,2.588),.092,.083,'oak')
    keel(k,(0.,-1.565,1.912),1.313,1.377,.45,.101,0.,north=True)
    shield(k,Front((-.64,-2.267),(.64,-2.267)),0.,.023,1.902,.234,'team')


def timber_walk(k,f,bays,z,h,solid):
    """One framed wall. The upper screen has daylight under its lintel."""
    for i in range(bays+1):
        u=f.length*(i/bays-.5)
        f.bar(k,u,0.,z+h*.5,.103,.121,h+.037,'tar')
        if i in (0,bays):
            k.beam(f(u,0.,z+h-.318),f(u+(.214 if i==0 else -.214),0.,z+h-.039),
                   .071,.071,'oak')
    for level in (.032,h*.469,h-.024):
        f.bar(k,0.,.012,z+level,f.length+.115,.126,.091,'oak')
    f.bar(k,0.,-.023,z+h*.228,f.length,.069,h*.425,'cut')
    if solid:
        f.bar(k,0.,-.067,z+h*.676,f.length,.042,h*.613,'shade')


def hall(k):
    x,y=-.216,.713
    footing=oblong(x,y,1.387,.819,.184)
    courses(k,footing,[(DECK-.018,.141,None),(.856,.132,'stone'),(1.056,.071,'stone'),
                       (1.123,.029,'quarry'),(1.182,.06,'tar')],top=True)
    for s in (-1,1):
        for i in range(5):
            u=x+(i-2)*.634
            k.beam((u,y+s*1.095,.828),(u,y+s*.771,2.223),.109,.147,'tar')
            k.beam((u,y+s*.818,1.827),(u,y+s*1.001,2.228),.081,.083,'cut')
        for t in (-1,1):
            k.beam((x+1.527*s,y+.722*t,.773),
                   (x+1.293*s,y+.613*t,2.217),.141,.132,'tar')
    corners=[(x-1.304,y-.744),(x+1.304,y-.744),(x+1.304,y+.744),(x-1.304,y+.744)]
    fronts=[Front(a,b) for a,b in zip(corners,corners[1:]+corners[:1])]
    for i,f in enumerate(fronts):
        timber_walk(k,f,2 if i%2 else 4,1.175,1.062,True)
    k.door(x,y-.834,1.178,.651,.856)
    # The raised inner landing sits above the sea-gate lintel from a distance.
    for j in range(5):
        k.box((x,y-1.408+.121*j,.74+j*.098),(.732,.128,.116),'oak')
    for j in (-1,0,1):
        shield(k,fronts[3],j*.448,.127,1.46,.191,'team' if not j else 'madder')
    # The outer roof is a skirt; the lantern passes through its ridge.
    keel(k,(x,y,2.216),3.119,2.27,.792,.208,.734,grass=True)
    k.box((x,y,2.876),(1.783,1.116,.661),'tar')
    k.box((x,y,3.115),(2.117,1.432,.148),'oak')
    k.box((x,y,3.177),(2.192,1.48,.063),'cut')
    corners=[(x-.94,y-.609),(x+.94,y-.609),(x+.94,y+.609),(x-.94,y+.609)]
    for i,(a,b) in enumerate(zip(corners,corners[1:]+corners[:1])):
        f=Front(a,b)
        timber_walk(k,f,2 if i%2 else 3,3.194,.746,False)
        for j in (-1,0,1):
            u=j*f.length*.304
            k.beam(f(u,-.123,2.893),f(u,.119,3.148),.078,.081,'cut')
            if i in (0,2,3):
                shield(k,f,u,.083,3.366,.162,'team')
    keel(k,(x,y,3.932),2.247,1.552,.676,.208,.949)


def bluff(k):
    """A sea-facing watch bay with an open firing gap under its low turf roof."""
    x,y=1.454,-.928
    for s in (-1,1):
        for t in (-1,1):
            k.beam((x+s*.464,y+t*.414,DECK-.027),(x+s*.336,y+t*.311,2.882),
                   .112,.104,'tar')
            k.beam((x+s*.432,y+t*.421,1.071),(x-s*.393,y+t*.329,1.914),
                   .077,.082,'oak')
    for h in (.911,1.354,1.886):
        k.box((x,y,h),(.927,.87,.119),'cut')
    k.box((x,y,2.049),(1.107,1.036,.134),'tar')
    k.box((x,y,2.256),(.931,.827,.357),'oak')
    k.box((x,y,2.421),(1.024,.932,.078),'cut')
    k.box((x,y,2.818),(1.06,.982,.139),'tar')
    Front((x-.5,y-.451),(x+.5,y-.451)).hang(k,'nordic_viking',2.42,.574,.797)
    k.roof((x,y,2.901),1.19,1.115,.489,'moss_tile','oak',hip=.258)


def fjell(k):
    shore(k)
    gate(k)
    hall(k)
    bluff(k)
