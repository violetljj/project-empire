"""An inverted boat above the feast. The hips flare out at the foot;
the centre of the ridge is open to a raised, separately framed smoke hood."""
from math import cos, sin

from picket_joinery import pin

AXIS=.295
STATIONS=(-1.,-.76,-.52,-.28,0.,.28,.52,.76,1.)
RAKES=(0.,.162,.348,.554,.778,1.)


def hull(u, t, lift=0.):
    v=abs(t)
    return (u*(1.201+.153*v), AXIS+.948*t*(1.-.032*u*u),
            1.051+.101*u*u+(.87+.097*u*u)*(1.-v)*(1.-.201*v)+lift)


def shingles(k):
    for i,(a,b) in enumerate(zip(STATIONS,STATIONS[1:])):
        for s in (-1,1):
            for j,(c,d) in enumerate(zip(RAKES,RAKES[1:])):
                if j==0 and abs(a+b)<.5:
                    continue
                k.sheet([hull(a,s*c),hull(a,s*d),hull(b,s*d),hull(b,s*c)],'tar')
            k.beam(hull(a,s),hull(b,s),.113,.099,'oak',bevel=True)
        if abs(a+b)>.5:
            k.beam(hull(a,0.,.049),hull(b,0.,.049),.151,.128,'oak',bevel=True)

    # Laths overlap the next course and show a worn, shadowed leading edge.
    # Damp forms runs down one shoulder rather than a chessboard of colours.
    for s in (-1,1):
        for row,(a,b) in enumerate(zip(RAKES,RAKES[1:])):
            left=-.969
            while left<.967:
                key=round((left+1.)*97.)+row*37+s*17
                span=.167+.027*sin(key*3.81)
                if left<-.966 and row%2:
                    span*=.59
                right=min(.969,left+span)
                if right>.907:
                    right=.969
                l,r=left+.002,right-.002
                left=right
                if row==0 and l<.274 and r>-.274:
                    if l<-.30:
                        r=-.278
                    elif r>.30:
                        l=.278
                    else:
                        continue
                u=(r+l)*.5
                shade=.61*sin(8.*u+1.33*s-.33*row)+.28*sin(26.*u+s)+.11*sin(key)
                mat='slate' if shade<-.46 or row==0 else 'coal'
                if shade>.56 and row>1:
                    mat='moss_tile'
                edge=s*(b+.015+.007*sin(key*5.))
                lip=.064+.007*cos(key*3.6)
                p=[hull(l,s*a,.025),hull(r,s*a,.025),
                   hull(r-.003,edge,lip),hull(l+.002,edge,lip)]
                k.panel(p[::s],mat)
                k.panel([p[3],p[2],hull(r-.003,edge,.013),hull(l+.002,edge,.013)][::s],'tar')


def hood(k):
    """A working louvre: the daylight slit runs right through the ridge."""
    for s in (-1,1):
        for t in (-1,1):
            x,y=s*.299,AXIS+t*.136
            k.beam((x,y,1.735),(x,y,2.057),.069,.065,'tar',bevel=True)
        k.beam((s*.344,AXIS-.173,1.772),(s*.344,AXIS+.173,1.772),.068,.063,'tar')
        k.beam((-.361,AXIS+s*.137,1.785),(.361,AXIS+s*.137,1.785),.057,.092,'soot')
        k.beam((-.384,AXIS+s*.149,1.981),(.384,AXIS+s*.149,1.981),.082,.076,'cut')
        # Firelight deep in the throat, far below the smoke hood.
        k.beam((-.29,AXIS+s*.084,1.763),(.29,AXIS+s*.084,1.763),.05,.044,'spice')
        for j in range(6):
            a,b=-.436+.145*j,-.436+.145*(j+1)
            fall=1.981+.025*(a+b)**2
            p=[(a,AXIS,2.187),(b,AXIS,2.187),
               (b,AXIS+s*.261,fall),(a,AXIS+s*.261,fall)]
            k.extrude([(x,y,z-.052) for x,y,z in p[::s]],(0.,0.,.052),'slate' if j%4 else 'coal')
        k.beam((s*.434,AXIS-.251,2.015),(s*.434,AXIS,2.198),.063,.063,'oak')
        k.beam((s*.434,AXIS,2.198),(s*.434,AXIS+.251,2.015),.063,.063,'oak')
    k.beam((-.469,AXIS,2.19),(.469,AXIS,2.19),.085,.087,'oak',bevel=True)


def endwall(k, s):
    """Short vertical lengths of split stave close the end inside the
    bargeboard. The braces carry a separate kingpost, not a painted truss."""
    beam=lambda a,b,r,m: k.beam(a,b,r,r,m,bevel=True)
    for side in (-1,1):
        for a,b in zip(RAKES,RAKES[1:]):
            lo,hi=hull(s,side*a,.068),hull(s,side*b,.068)
            beam(lo,hi,.109,'oak')
            k.beam(hull(s*1.031,side*a,.041),hull(s*1.031,side*b,.041),.047,.038,'cut')
    for i in range(12):
        u,v=i/6.-1.,(i+1)/6.-1.
        a,b=hull(s,u),hull(s,v)
        p=[(s*1.118,a[1],1.098),(s*1.118,b[1],1.098),
           (s*1.118,b[1],b[2]-.025),(s*1.118,a[1],a[2]-.025)]
        k.extrude(p[::s],(.048*s,0.,0.),'shade' if i in (1,5,8) else 'tar')
    beam((s*1.18,AXIS-.936,1.118),(s*1.18,AXIS+.936,1.118),.142,'oak')
    beam((s*1.184,AXIS,1.118),(s*1.184,AXIS,2.141),.136,'cut')
    for t in (-1,1):
        beam((s*1.185,AXIS+t*.601,1.119),(s*1.185,AXIS,1.706),.086,'oak')
        beam((s*1.182,AXIS+t*.342,1.119),(s*1.205,AXIS+t*.342,1.635),.066,'oak')
        pin(k,(s*1.247,AXIS+t*.593,1.133),s,.041,.021,'iron','x')


def prow(k):
    """A carved wolf's head to the east and a turned stern to the west."""
    def profile(points, thickness, material):
        p=[(1.118+u,AXIS+thickness*.5,2.057+v) for u,v in points]
        if sum(a*d-b*c for (a,b),(c,d) in zip(points,points[1:]+points[:1]))<0:
            p.reverse()
        k.extrude(p,(0.,-thickness,0.),material)

    profile([(-.163,.072),(.016,-.021),(.131,.032),(.161,.266),(.032,.342),
             (.02,.208),(-.063,.143)],.142,'oak')
    profile([(.035,.247),(-.034,.483),(.113,.352),(.132,.456),(.199,.298),
             (.291,.244),(.342,.231),(.339,.148),(.244,.149),(.13,.201)],.129,'cut')
    profile([(.295,.232),(.357,.252),(.353,.169),(.313,.153)],.139,'tar')
    profile([(.101,.192),(.24,.09),(.31,.086),(.265,.048),(.086,.074)],.098,'oak')
    profile([(.234,.168),(.276,.15),(.254,.105)],.091,'fossil')
    for s in (-1,1):
        pin(k,(1.257,AXIS+s*.065,2.343),s,.05,.013,'shade')
        pin(k,(1.265,AXIS+s*.077,2.343),s,.024,.007,'gold')
        k.beam((1.051,AXIS+s*.074,2.157),(1.197,AXIS+s*.074,2.301),.024,.033,'cut')
    curl=[(-1.064,2.085),(-1.232,2.204),(-1.321,2.331),(-1.297,2.435),
          (-1.204,2.478),(-1.131,2.431),(-1.125,2.373),(-1.175,2.359)]
    for i,((x,z),(u,h)) in enumerate(zip(curl,curl[1:])):
        r=.134-i*.014
        k.beam((x,AXIS,z),(u,AXIS,h),r,r,'cut' if i==6 else 'oak',bevel=True)


def roof(k):
    shingles(k)
    for s in (-1,1):
        endwall(k,s)
    hood(k)
    prow(k)
