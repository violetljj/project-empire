"""A customs pavilion, lateen-rigged dhow quay and imperial lantern harbour."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from dock_boats import paddle, slip
from dock_tackle import bale, barrel, line, post, signal, windlass


def battened(k):
    """A reed-battened lug lowered halfway for patching, late afternoon sun behind it."""
    x, y = .887, .126
    post(k, x, y, 2.839, trim='gold')
    def sheet(u, v):
        p = u*(.716+.214*v)
        # The lower after corner is gathered up, the upper one stretched.
        lift = .236*p-.118*u*u*(1.-v)
        billow = .054*(1.-u*u)*sin(pi*v)+.019*sin(5*pi*v)
        return (x+.434*p-.093-billow, y-.922*p-.057-billow*.48,
                1.624+v*.872+lift+.061*v*u*u)
    for j, tone in enumerate(('madder','clay','madder','clay','honey')):
        a, b = j/5, (j+1)/5
        for i in range(4):
            u, v = i*.5-1, i*.5-.5
            k.sheet([sheet(u,a),sheet(v,a),sheet(v,b),sheet(u,b)],tone)
            k.beam(sheet(u,a),sheet(v,a),.029,.034,'tar')
            if j==4:
                k.beam(sheet(u,1.),sheet(v,1.),.041,.042,'cut')
    for s in (-1,1):
        for j in range(5):
            k.beam(sheet(s,j/5),sheet(s,(j+1)/5),.019,.027,'gold')
        k.beam(sheet(s,1.),(x,y,2.809),.02,.023,'reed')
    for t in (0.,.4,.8):
        k.beam(sheet(0.,t),(x,y,1.624+.872*t),.037,.03,'oak')
    line(k,sheet(1,0.),(.91,-.813,1.181),.024)
    line(k,sheet(-1,0.),(.658,1.261,.881),.031)
    windlass(k,.908,-.819,metal='tar')
    signal(k,x,y,2.826)


def customs(k):
    """A two-bay landing hall. The west face is timber lattice, open to the tide."""
    from east_asia_roofs import lamp, post as pillar, screen, tiles
    x,y = -.735,.873
    k.box((x,y,.941),(1.264,1.012,.134),'stone')
    for s in (-1,1):
        u=x+s*.534
        for v in (.459,1.284):
            pillar(k,u,v,.995,1.926,.101)
        k.box((u,y,1.928),(.146,1.123,.083),'oxblood')
        k.box((x,y+s*.402,1.92),(1.282,.117,.134),'oxblood')
    k.box((x,1.262,1.451),(1.074,.096,.922),'plaster')
    for j in range(5):
        k.box((x+(j-2)*.192,1.315,1.546),(.051,.054,.471),'oxblood')
    for z in (1.294,1.788):
        k.box((x,1.318,z),(1.093,.063,.071),'oxblood')
    k.box((-1.271,.853,1.202),(.089,.755,.409),'oxblood')
    for j in range(5):
        k.box((-1.273,.619+.127*j,1.571),(.081,.038,.407),'oak')
    k.box((-1.28,.862,1.718),(.084,.776,.077),'oxblood')
    screen(k, x,1.213,1.294,.873,.431,wood='oxblood')
    tiles(k,(x,y,1.972),1.445,1.162,.556,.088,'jade',gilt=True)
    lamp(k,-.376,.396,1.896,.407)
    standard(k,'east_asia',(-1.372,.857,1.718),.602,.697,(0.,-1.))
    k.box((x,.374,.927),(.966,.206,.109),'sill')
    bale(k,-.999,.865,1.006,.416,.386,.245,'wine')
    bale(k,-.611,.78,1.005,.261,.372,.273)
    bale(k,.945,.891,w=.442,d=.388,h=.288,skin='indigo')
    # A low red rail along the shorter finger; leave a clear boarding gate.
    for v in (-1.114,-.451,.18):
        k.box((-.601,v,1.054),(.058,.065,.352),'oxblood')
        k.drum((-.601,v,1.216),.059,.029,.085,6,'gold')
    for z in (1.047,1.186):
        k.box((-.601,-.464,z),(.061,1.426,.053),'oxblood')
    barrel(k,-1.003,-.018,.163)
    paddle(k,(-1.081,-1.039,.904),(-.865,-.243,.886))
    battened(k)


def lateen(k):
    """A raking spar and a loose triangular leech, cork-coloured border on ivory."""
    x,y = .906,.161
    post(k,x,y,2.661)
    a,b,c=(.427,1.214,1.723),(1.251,-.776,2.927),(1.293,-.909,1.377)
    def surface(u,v):
        # Triangular cut: a straight luff sewn to the spar, a fuller foot.
        p = [a[i]*(1-u)+(b[i]*(1-v)+c[i]*v)*u for i in range(3)]
        p[0] -= .114*sin(pi*u)*v+.076*sin(pi*v)*u
        p[1] -= .063*sin(pi*u)*v
        p[2] -= .112*v*sin(pi*u)
        return tuple(p)
    k.beam(a,b,.054,.059,'oak')
    for i,tone in enumerate(('honey','linen','linen','linen','snow','linen','honey')):
        p,q=i/7,(i+1)/7
        for j in range(5):
            u,v=j/5,(j+1)/5
            face = [surface(p,u),surface(q,u),surface(q,v)]
            if i:
                face.append(surface(p,v))
            k.sheet(face,tone)
        k.beam(surface(p,1.),surface(q,1.),.025,.021,'cut')
    k.beam((x,y,2.612),a,.028,.022,'reed')
    k.beam((x,y,2.612),b,.03,.024,'reed')
    k.beam((x,y,2.422),(.831,.22,2.296),.054,.057,'tar')
    k.beam(a,(.638,1.191,.885),.023,.022,'reed')
    line(k,c,(1.272,-1.352,1.036),.038,.023)
    signal(k,x,y,2.659,.67)


def caravan(k):
    """High wind tower behind a blue and white open-sided spice awning."""
    x,y=-.737,.918
    k.box((x,y,.981),(1.236,.976,.202),'sand')
    k.box((x,y,1.365),(1.168,.91,.636),'lime')
    k.box((x,y,1.694),(1.299,1.047,.103),'plaster')
    k.box((x,y,1.625),(1.231,.986,.062),'turquoise')
    # The windcatcher has a dark, open throat. Four dressed piers turn the
    # breeze in to the loft, between a turquoise sill and inset cornice.
    u,v=-.972,.934
    k.box((u,v,1.854),(.604,.617,.237),'sand')
    k.box((u,v,1.991),(.644,.652,.076),'turquoise')
    k.box((u,v,2.057),(.598,.607,.087),'fossil')
    for s in (-1,1):
        for t in (-1,1):
            k.box((u+.233*s,v+.233*t,2.419),(.125,.117,.693),'lime')
        k.box((u,v+.241*s,2.392),(.058,.135,.682),'sand')
        k.box((u+.239*s,v,2.395),(.132,.06,.67),'sand')
        k.box((u,v+.264*s,2.657),(.683,.076,.074),'chalk')
        k.box((u+.265*s,v,2.65),(.077,.69,.072),'chalk')
    loop=None
    for z,r,m in ((2.707,.313,'lime'),(2.746,.342,'lime'),(2.796,.338,'turquoise'),
                  (2.834,.352,'gold'),(2.834,.201,'chalk'),(2.704,.194,'shade')):
        ring=[(u+a*r,v+b*r,z) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
        if loop:
            k.join(loop,ring,m)
        else:
            under=ring
        loop=ring
    k.join(loop, under, 'sill')
    for v in (.631,1.21):
        k.box((-.161,v,1.367),(.063,.128,.287),'shade')
    k.box((x,1.38,1.341),(.944,.071,.13),'turquoise')
    k.drum((-.449,.868,1.727),.286,.277,.084,10,'chalk')
    k.dome((-.449,.868,1.799),.262,.213,10,'turquoise',3)
    k.door(-.581,.449,.979,.466,.541)
    for v in (.635,.885,1.135):
        k.box((-1.32,v,1.356),(.032,.103,.342),'shade')
    k.box((-1.321,.91,1.528),(.069,.826,.057),'fossil')
    standard(k,'desert_oasis',(-1.423,.879,1.533),.604,.57,(0.,-1.))
    for u in (-1.287,-.544):
        k.box((u,-.387,1.215),(.069,.081,.676),'oak')
        k.beam((u,-.39,1.494),(u,.491,1.611),.052,.064,'cut')
    k.box((-.915,-.388,1.503),(.87,.067,.078),'oak')
    def fabric(u,v):
        return -.916+u*.409, .479-v*.921, 1.674-.131*v-.288*v*(1-v)-.042*(1-u*u)
    for i in range(5):
        a,b=2*i/5-1,2*(i+1)/5-1
        for j in range(4):
            v,t=j/4,(j+1)/4
            k.sheet([fabric(a,v),fabric(b,v),fabric(b,t),fabric(a,t)],
                    'indigo' if i%2==0 else 'linen')
    for j,(u,v) in enumerate(((-1.139,-.087),(-.862,.072),(-.834,-.379))):
        k.pot(u,v,.876,.143,.323,'clay' if j!=1 else 'jade')
    bale(k,.919,-.385,w=.428,d=.341,h=.26,skin='madder')
    bale(k,.923,-.397,1.143,.383,.28,.205)
    k.pot(1.162,1.181,.878,.177,.456,'clay')
    k.pot(.919,.835,.881,.17,.419,'turquoise')
    lateen(k)


def pharos(k):
    """A Roman breakwater with a real vault over the rear winch and a night lantern."""
    from byzantine_med import _cupola, _walk
    x,y=-.951,.76
    for a,b,z,h,m in ((.459,.42,.871,.235,'sill'),(.431,.373,1.087,.47,'brick'),
                      (.392,.359,1.546,.399,'plaster'),(.395,.416,1.928,.086,'brick'),
                      (.435,.444,1.996,.101,'chalk')):
        k.drum((x,y,z),a,b,h,8,m)
    for i in range(6):
        a=tau*i/6
        k.drum((x+.298*cos(a),y+.298*sin(a),2.071),.052,.045,.385,6,'chalk')
    k.drum((x,y,2.074),.117,.175,.285,8,'amber')
    k.drum((x,y,2.421),.398,.396,.092,12,'brick')
    _cupola(k,x,y,2.49,.402,.324,flutes=6)
    standard(k,'byzantine_med',(-1.422,.773,2.005),.462,.679,(0.,-1.))
    _walk(k,(-.505,.472,1.323),.503,.873,1.437,1.969,.089,.179)
    k.box((.412,1.296,1.409),(1.829,.221,1.055),'brick')
    for u in (-.484,.461,1.298):
        k.box((u,.925,1.921),(.142,1.06,.168),'chalk')
        k.box((u,1.205,1.405),(.18,.14,1.013),'chalk')
    k.roof((.394,.898,2.026),2.002,1.114,.309,'terra','brick',hip=.249)
    k.box((.417,1.207,1.959),(1.871,.391,.156),'plaster')
    windlass(k,.162,.732,metal='gold')
    for u,v in ((-1.121,-.192),(-.771,.055),(-.93,-.485)):
        k.pot(u,v,.88,.141,.361,'clay')
    for j in range(3):
        u=-.235+.631*j
        k.box((u,1.413,1.316),(.321,.058,.416),'shade')
        k.box((u,1.413,1.079),(.44,.086,.082),'chalk')
        k.arch((u,1.412,1.515),.153,.071,.074,'chalk',7)
        k.box((u,1.424,1.382),(.047,.056,.584),'gold')
    # Tall unloading arm off the starboard pier; carry one amphora in its sling.
    post(k,.987,-.225,2.316,trim='gold')
    signal(k,.987,-.225,2.311,.84)
    head=(.65,-1.154,2.165)
    k.beam((.987,-.225,1.497),head,.084,.081,'cut')
    k.beam((.987,-.225,2.278),head,.027,.025,'tar')
    k.pot(.65,-1.154,1.205,.143,.338,'clay')
    for s in (-1,1):
        k.beam(head,(.65+.131*s,-1.154,1.372),.022,.023,'reed')
    k.beam((.65,-1.154,2.13),(.65,-1.154,1.519),.017,.023,'tar')


def quay(k, style):
    slip(k, style)
    if style == 'east_asia':
        customs(k)
    elif style == 'desert_oasis':
        caravan(k)
    else:
        pharos(k)
