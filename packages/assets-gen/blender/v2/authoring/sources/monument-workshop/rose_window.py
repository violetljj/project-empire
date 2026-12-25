"""The guild of glass. A cruciform basilica with a lantern above the crossing.

Four decorated gables, two open bell chambers, stone fliers transferring thrust
to weathered piers below. The high rose is set back into a projecting archivolt.
"""
from math import sin,cos,pi,tau
from gauge import point, board, jewel, lathe, fillet
from marvel_crowns import ensign


def rose(k,f,h,r):
    def p(i,rho,depth):
        a=tau*i/48
        return f(rho*r*cos(a),h+rho*r*sin(a),depth)
    k.panel([p(i,1.,.025) for i in range(48)], 'shade')
    for i in range(48):
        mat = 'pomegranate' if i%4 in (0,3) else 'sapphire'
        k.panel([p(i,.254,.034),p(i,.918,.034),p(i+1,.918,.034),p(i+1,.254,.034)],mat)
    for radius, offset, width, mat in [(1.,.061,.078,'granite'),(.932,.111,.041,'chalk'),
                                       (.849,.099,.019,'gold'),(.28,.088,.034,'chalk')]:
        fillet(k,[p(j, radius, offset) for j in range(49)],r*width,mat)
    for q in range(12):
        i=q*4
        k.beam(p(i,.277,.09),p(i,.921,.09),.047*r,.046,'chalk')
        # Paired trefoils inside one radial light.
        for sign in (-1,1):
            path = [p(i+sign*(1.-cos(j*pi/4)),.596+.142*sin(j*pi/4),.093) for j in range(5)]
            fillet(k,path,.019*r,'fossil',4)
        jewel(k,f,r*.765*cos((i+2)*pi/24),h+r*.765*sin((i+2)*pi/24),.048,.043*r,.058*r,'amber')
    jewel(k,f,0,h,.029,.244*r,.244*r,'sapphire',12)
    jewel(k,f,0,h,.103,.107*r,.107*r,'gold')


def pointed(k,f,w,spring,bottom,mat,door=False):
    path = [(-w,bottom),(-w,spring)]
    path.extend([(w*i/6,spring+1.36*w*(1.-abs(i)/6)**.61) for i in range(-5,7)])
    path.append((w,bottom))
    k.panel([f(u,v,.021) for u,v in reversed(path)],mat)
    offsets = [(.038,.036,'chalk')]
    if door:
        offsets.extend([(.137,.062,'quarry'),(.203,.045,'chalk')])
    for d,sz,m in offsets:
        fillet(k,[f(u*(1.+.49*d),v+min(v-bottom,1.)*d*.35,d) for u,v in path],sz,m,6)
    if door:
        for j in range(-4,5):
            x = w*j/4.7
            board(k,f,x,(bottom+spring)/2,.049,.015,spring-bottom,.045,'tar')
        for q in (.54,1.22):
            board(k,f,0,q,.066,w*1.95,.059,.051,'iron')
        for s in (-1,1):
            jewel(k,f,s*.102,.891,.088,.06,.063,'gold')
    else:
        k.beam(f(0,bottom,.045),f(0,spring,.045),.034,.035,'fossil')
        for s in (-1,1):
            k.beam(f(0,spring-.06,.045),f(s*w*.71,spring+.48*w,.045),.031,.035,'chalk')


def spike(k,x,y,z,r,h):
    arch = [(0,.976,'granite'),(.055,1.136,'chalk'),(.105,.831,'coal'),
            (.811,.213,'slate'),(.844,.237,'gold'),(.915,.11,'stone'),(1.,.022,'gold')]
    lathe(k,x,y,[(z+a*h,b*r,m) for a,b,m in arch],8)
    if r>.25:
        for j in range(8):
            a=tau*j/8
            k.beam((x+r*.89*cos(a),y+r*.89*sin(a),z+.088*h),
                   (x+r*.196*cos(a),y+r*.196*sin(a),z+.818*h),.048,.048,'copper')


def tower(k,s):
    x=1.602*s
    y=-2.076
    for z,w,h,m in [(1.763,1.236,3.22,'lime'),(.403,1.433,.437,'granite'),
                    (1.163,1.349,.118,'chalk'),(2.235,1.361,.182,'quarry'),
                    (3.42,1.372,.279,'granite'),(3.586,1.444,.093,'chalk'),
                    (4.733,1.305,.213,'quarry'),(4.886,1.458,.135,'chalk')]:
        k.box((x,y,z),(w,w,h),m)
    lathe(k,x,y,[(3.767,.284,'gold'),(3.827,.312,'bronze'),(3.893,.236,'gold'),
                 (4.211,.176,'bronze'),(4.26,.044,'gold'),(4.64,.045,'tar')])
    for a,b in [(-1,0),(1,0),(0,-1),(0,1)]:
        f=point((x+.539*a,y+.539*b,0),(a,b))
        k.beam(f(-.535,4.219),f(0,4.563),.108,.19,'chalk')
        k.beam(f(.535,4.219),f(0,4.563),.108,.19,'chalk')
        board(k,f,0,4.501,-.01,1.178,.123,.194,'granite')
    for i in (-1,1):
        for j in (-1,1):
            a,b=x+i*.531,y+j*.531
            k.box((a,b,2.514),(.229,.229,4.536),'chalk')
            for z in (3.681,4.297,5.031):
                k.box((a,b,z),(.268,.268,.115),'granite')
            spike(k,a,b,4.938,.157,.883)
    spike(k,x,y,4.931,.688,2.213)
    f=point((x,y-.628,0),(0,-1))
    pointed(k,f,.301,1.769,.699,'sapphire')
    ensign(k,'west_europe',(x,y-.724,3.389),.821,1.385)
    g=point((x+s*.628,y,0),(s,0))
    for i in (-1,1):
        pointed(k,lambda u,v,d:g(u+i*.238,v,d),.147,3.066,2.347,'sapphire')
    ensign(k,'west_europe',(x+s*.718,y,2.265),.80,1.505,(0.,s))


def gable(k,at,face):
    f=point((*at,0),face)
    for z,w,depth,m in [(3.89,2.179,.116,'granite'),(4.04,2.288,.131,'chalk'),
                        (2.03,2.159,.142,'quarry')]:
        board(k,f,0,z,.036,w,depth,.146,m)
    # Degree of relief increases on the raking cornice.
    k.sheet([f(-1.087,4.016,.013),f(1.087,4.016,.013),f(0,5.446,.013)],'lime')
    for s in (-1,1):
        k.beam(f(s*1.139,4.011,.069),f(0,5.498,.069),.117,.144,'chalk')
        for j in range(5):
            h = 4.12+j*.253
            p = f(s*(1.083-.205*j),h,.066)
            lathe(k,p[0],p[1],[(h,.061,'chalk'),(h+.147,.078,'chalk'),(h+.221,.017,'gold')],6)
    jewel(k,f,0,4.489,.036,.264,.301,'sapphire',12)
    rose(k,f,3.026,.801)
    pointed(k,f,.609,1.163,.214,'oak',True)
    for s in (-1,1):
        board(k,f,s*.843,1.051,.074,.191,1.732,.24,'granite')
        board(k,f,s*.844,1.879,.119,.293,.192,.27,'chalk')
    if face[0]:
        for s in (-1,1):
            board(k,f,.977*s,1.986,.099,.211,3.65,.37,'granite')
            board(k,f,.977*s,.462,.128,.331,.804,.483,'quarry')
            board(k,f,.977*s,2.421,.14,.253,.142,.402,'chalk')
            x,y,z=f(.977*s,3.77,.112)
            spike(k,x,y,z,.192,1.038)
            for t in (-1,1):
                g=point((at[0]-face[0]*.397,t*1.035,0),(0,t))
                pointed(k,g,.186,2.873,.92,'sapphire')
    for j in range(4):
        x,y,z=f(0,0,.124+j*.101)
        k.box((x,y,.11-.019*j), (1.968,.248,.209-.041*j) if face[0]==0 else (.248,1.968,.209-.041*j),'quarry')


def fliers(k):
    # Third-order compression arch, doubled to catch direct light.
    for s in (-1,1):
        for i,y in enumerate((-1.169,1.102,1.974,2.717)):
            x=2.22*s
            k.box((x,y,1.176),(.442,.326,2.107),'stone')
            k.box((x,y,.477),(.61,.502,.621),'granite')
            k.box((x,y,2.181),(.511,.464,.243),'chalk')
            spike(k,x,y,2.257,.192,.922)
            for side in (-1,1):
                path = [(s*(1.082+1.108*t), y+side*.078, 3.897-.77*t-.962*t**3)
                        for t in (0,.2,.4,.6,.75,.89,1)]
                fillet(k,path,.097,'chalk',7)
            k.beam((s*1.103,y,3.191),(x,y,1.662),.176,.147,'quarry')
        for j in range(3):
            y=1.115+.681*j
            f=point((s*1.078,y,0),(s,0))
            pointed(k,f,.23,3.392,2.325,'sapphire' if j!=1 else 'pomegranate')


def carve(k):
    k.box((0,0,.12),(5.77,5.783,.181),'granite')
    k.box((0,0,2.101),(2.13,5.689,3.815),'lime')
    k.box((0,0,2.081),(5.828,2.051,3.766),'stone')
    for d in ('x','y'):
        k.roof((0,0,4.002),5.731,2.27,1.416,'slate','tar',0.,axis=d)
    for s in (-1,1):
        gable(k,(0,s*2.849),(0,s))
        gable(k,(s*2.917,0),(s,0))
        tower(k,s)
        # The aisle ends terminate behind the fliers.
        k.box((s*1.358,1.878,1.062),(.708,1.736,1.771),'lime')
        k.roof((s*1.36,1.869,1.942),.831,1.868,.569,'copper',hip=.248,axis='y')
    fliers(k)
    lathe(k,0,0,[(3.993,1.164,'quarry'),(5.43,1.167,'lime'),(5.514,1.24,'granite'),
                 (5.672,1.221,'chalk'),(6.456,1.086,'stone'),(6.534,1.244,'chalk')],8)
    for i in range(8):
        a=(i+.5)*pi/4
        x,y=cos(a),sin(a)
        f=point((1.094*x,1.094*y,0),(x,y))
        pointed(k,f,.171,6.121,5.681,'sapphire')
        x,y=cos(i*pi/4),sin(i*pi/4)
        k.drum((1.117*x,1.117*y,5.452),.109,.102,1.017,8,'quarry')
        spike(k,1.122*x,1.122*y,6.49,.164,.783)
    spike(k,0,0,6.529,1.072,2.707)
    for i in range(16):
        a=tau*i/16
        k.drum((1.169*cos(a),1.169*sin(a),6.346),.048,.065,.162,6,'gold')
    k.drum((0,0,9.113),.039,.025,.432,8,'gold')
    k.beam((-.127,0,9.395),(.127,0,9.395),.054,.058,'gold')
    k.beam((0,-.127,9.395),(0,.127,9.395),.054,.058,'gold')
