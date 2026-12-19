"""Open paddocks, hitching rails and raised mangers.

The rails frame a horse-sized gap at the foot of the approach. On the
far side the shadows of individual bays alternate with the sunlit yard.
"""
from math import cos, pi, sin, tau

from bastion_standards import standard
from stable_horses import horse


def litter(k, x, y, rx, ry, mat='loam'):
    ring = [(x+cos(i*tau/15)*rx*(.89+.09*cos(i*4.8)),
             y+sin(i*tau/15)*ry*(.93+.066*sin(i*4.3)), .044) for i in range(15)]
    for j in range(15):
        k.panel([ring[j-1], ring[j], (x, y, .041)], mat)


def rail(k, pts, *, high=.514, trim='cut', canvas=None):
    for x, y in pts:
        k.drum((x,y,.029),.052,.045,high,7,'tar')
        k.drum((x,y,high-.029),.064,.051,.063,7,trim)
    for (a,b),(c,d) in zip(pts,pts[1:]):
        for z in (.194,high-.096):
            k.beam((a,b,z),(c,d,z),.041,.063,'oak')
        if canvas:
            for h1,h2,m in [(high-.081,.246,canvas),(.246,.209,'honey')]:
                def pt(u,z):
                    return (a+(c-a)*u+.026*(d-b),b+(d-b)*u-.026*(c-a),z)
                k.sheet([pt(.16,h1),pt(.84,h1),pt(.84,h2),pt(.16,h2)],m)


def crib(k, x, y, z=.038, length=.695, rotation=0., stone=False):
    """A tapering stone trough filled almost to the lip, or a stave manger."""
    lo, hi = ('sill','quarry') if stone else ('oak','tar')
    a,b = cos(rotation), sin(rotation)
    def at(u,v,h):
        return x+a*u-b*v, y+a*v+b*u, z+h
    def rim(w, t, h):
        return [at(i*w, j*t, h) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    w = length*.5
    for sign in (-1,1):
        k.beam(at(.69*w*sign,-.124,.053),at(.69*w*sign,.124,.053),.081,.121,lo)
    r0,r1,r2 = rim(w-.031,.098,.05),rim(w,.151,.261),rim(w-.039,.109,.261)
    k.join(r0,r1,lo)
    k.join(r1,r2,hi)
    r3 = rim(w-.047,.098,.219)
    k.join(r2,r3,lo)
    k.panel(r3,'copper' if stone else 'straw')
    for s in (-1,1):
        k.beam(at(-w,.139*s,.215),at(w,.139*s,.215),.037,.041,hi)
        if not stone:
            k.beam(at(.64*w*s,.098,.044),at(.64*w*s,.152,.247),.043,.038,'cut')
            p,q = at(.43*w*s,-.09,.228),at(.43*w*s,.09,.224)
            k.beam(p,q,.32*w,.078,'reed')


def truss(k,x,y,z=.046):
    """A sheaf bound at two places; the sawn ends are turned to the path."""
    def face(v,r):
        return [(x+r*cos(j*tau/8),y+v,z+.137+r*sin(j*tau/8)) for j in range(8)]
    k.extrude(face(.203,.149),(0,-.406,0),'reed')
    for v in (-.228,.191):
        k.extrude(face(v+.03,.16),(0,-.03,0),'tar')
    k.panel(face(-.23,.132),'straw')
    k.panel(face(-.233,.078),'gold')
    k.panel(face(-.237,.038),'reed')


def farrier(k,x,y,z,r):
    """An open-ended forged shoe. It is hardware, not the team emblem."""
    k.arch((x,y,z),r*.67,r*.286,.048,'gold',n=10)
    for s in (-1,1):
        k.box((x+r*.807*s,y,z-.292*r),(.276*r,.046,.655*r),'gold')
        k.box((x+r*.802*s,y,z-.594*r),(.352*r,.053,.216*r),'honey')
        k.box((x+r*.798*s,y-.027,z-.29*r),(.085*r,.022,.109*r),'shade')


def shed(k, z, timber, wall, rail_top, x0=-1.254, span=.824, front=.252):
    """Three feeding bays. Posts carry a separate floor over the bressummer."""
    back = 1.264
    width, mid = span*3, x0+span*1.5
    k.box((mid,back,z*.49),(width,.126,z*.98),wall)
    k.box((mid,back+.043,z*.26),(width+.082,.142,.083),timber)
    for i in range(4):
        x=x0+i*span
        for y in (back,front):
            k.box((x,y,z*.507),(.107,.119,z),timber)
            k.box((x,y,.138),(.152,.156,.223),'sill')
            k.box((x,y,z-.146),(.142,.153,.096),rail_top)
        k.box((x,(front+back)*.5,.297),(.062,back-front,.407),wall if i in (0,3) else 'oak')
        k.box((x,(front+back)*.5,.516),(.093,back-front,.053),rail_top)
        k.beam((x,front,.617),(x,.717,z-.049),.06,.066,timber)
        k.box((x,.725,z-.022),(.127,1.389,.13),timber)
        if i==3:
            continue
        u=x+.5*span
        k.box((u,back-.109,.713),(.516,.132,.063),timber)
        k.box((u,.918,.092),(span-.084,.59,.113),'straw')
        for s in (-1,1):
            k.beam((u+s*(span*.5-.041),front,z-.32),
                   (u+s*.145,front,z-.077),.061,.071,rail_top)
        if i != 1:
            for a in (.177,.369):
                k.box((u,front,a),(span,.053,.132),'oak')
            k.beam((u-.313,front-.047,.127),(u+.29,front-.047,.416),.049,.057,'cut')
    k.box((mid,front,z-.064),(width+.289,.15,.154),rail_top)
    k.box((mid,.744,z+.067),(width+.131,1.16,.124),wall)


def remounts(k):
    """The remount herd travels with the khanate. Nothing is built in stone."""
    from steppe_nomad import _fly, _guy, _rug, _saddle
    from watch_frontier import pennon

    litter(k,-.032,-.358,1.44,.989)
    horse(k,(-.284,-.774),-.389,.757,'chestnut',cloth='indigo')
    horse(k,(.267,-.156),pi-.259,.705,'grey_mare',relaxed=True)
    rail(k,[(-1.294,.323),(-1.361,-.381),(-1.103,-1.17),(-.478,-1.321)],high=.446)
    rail(k,[(.353,-1.329),(1.119,-1.156),(1.366,-.449),(1.311,.268)],high=.465)
    crib(k,1.032,-.587,length=.57,rotation=1.38)
    _rug(k,-.802,-1.247,.392,.48,.299,'madder')

    # Octagonal felt tack tent open on one face. A high pole takes the pennon.
    cx,cy,r=-.421,.765,.636
    edge=[(cx+r*cos((j+.5)*pi/4),cy+r*sin((j+.5)*pi/4),1.004) for j in range(8)]
    _fly(k,(cx+.027,cy,1.482),edge,braid='madder',simple=True)
    for i,a in enumerate(edge):
        b=edge[(i+1)%8]
        def pt(v,t):
            # The fly's loose hem hangs outside the taut felt wall.
            return cx+.96*(a[0]+(b[0]-a[0])*v-cx),cy+.96*(a[1]+(b[1]-a[1])*v-cy),t
        _guy(k,a,stake=False)
        k.beam(pt(0,.022),a,.043,.051,'oak')
        if i==5:
            continue
        for low,top,m in ((.032,.157,'madder'),(.157,.796,'felt'),(.796,.849,'indigo'),(.849,.981,'felt')):
            k.sheet([pt(0,low),pt(1,low),pt(1,top),pt(0,top)],m)
        for s in (0,1):
            k.beam(pt(s,.169),pt(1-s,.755),.023,.033,'cut')
    for i in (2,4,7):
        x,y,z=edge[i]
        u=cx+(x-cx)*1.395
        k.beam((x,y,z+.019),(u,y,.054),.017,.018,'linen')
        k.box((u,y,.137),(.059,.054,.236),'oak')
    pennon(k,cx+.027,cy,1.667,.524,.232)
    standard(k,'steppe_nomad',(cx-.696,cy,.812),.462,.523,(0.,-1.))
    _saddle(k,.863,.774,.035,1.225,across=True,blanket='team')
    for s in (-1,1):
        k.beam((.863,.774,.753),(.863+s*.261,.774,.71),.047,.059,'tar')
    truss(k,.53,1.16)


def build(k,style):
    if style=='steppe_nomad':
        remounts(k)
        return
    from stable_halls import eastern, guild, nordic
    from stable_arcades import cistern, hippodrome
    {'east_asia':eastern, 'ironforge_guild':guild, 'nordic_viking':nordic,
     'desert_oasis':cistern, 'byzantine_med':hippodrome}[style](k)
