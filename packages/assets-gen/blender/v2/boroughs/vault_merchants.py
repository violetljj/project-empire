"""The tribute yard and the assay court of the oasis."""
from math import sin, cos, pi
from vault_balance import balance, chest, seal, weigh
from bastion_standards import standard
from siege_fittings import turn
from keep_stone import courses, roundel, oblong, loopholes, rake
from steppe_nomad import _fly, _tug
from desert_oasis import _screen


def gallows(k):
    """The great steelyard hangs well forward of a braced timber bipod."""
    x,y,angle=.694,-.873,-.609
    first=len(k.verts)
    for s in (-1,1):
        a=s*.334
        k.box((a,.434,.139),(.201,.59,.199),'tar')
        k.beam((a,.409,.201),(s*.111,.391,2.751),.123,.128,'oak',True)
        k.beam((a,.191,.226),(s*.271,.427,1.13),.094,.113,'cut')
        k.beam((s*.324,.402,.309),(-s*.163,.382,1.833),.084,.068,'tar')
        for h in (.256,1.139,2.54):
            k.box((s*(.353-.091*h),.397,h),(.151,.165,.076),'cut')
    for h,w in ((.264,.788),(1.173,.691),(2.614,.442)):
        k.box((0.,.451,h),(w,.175,.132),'tar')
    k.beam((0.,.381,1.837),(0.,-.029,2.704),.118,.093,'cut')
    k.beam((0.,.691,2.813),(0.,-.127,2.813),.171,.152,'tar')
    k.box((0.,.012,2.663),(.079,.077,.377),'gold')
    k.box((0.,.391,2.803),(.454,.269,.114),'cut')
    turn(k,first,x,y,angle)
    balance(k,x,y,2.338,angle=angle,depth=.971,arm=.532,r=.222,wood='oak')


def canopy(k):
    """Low, rectangular, slightly crowned roof with a patterned storm flap."""
    def cover(i,j):
        u=i/4-1
        t=j/6
        return -.049+1.229*u,-.281+1.573*t,1.446+.531*(1-u*u)+.046*cos(t*6*pi)
    for i in range(8):
        for j in range(6):
            p=cover(i,j)
            q=cover(i+1,j)
            k.sheet([p,q,cover(i+1,j+1),cover(i,j+1)],'felt')
            if not j%2:
                k.beam(p,q,.043,.051,'cut' if j else 'oxblood')
        for j in (0,6):
            a,b=cover(i,j),cover(i+1,j)
            k.sheet([a,(*a[:2],1.451),(*b[:2],1.451),b],'felt')
            k.beam(a,b,.063,.067,'oxblood')
            k.sheet([(*a[:2],1.451),(*b[:2],1.451),(*b[:2],1.296),(*a[:2],1.296)],
                    'indigo')
            k.beam((*a[:2],1.448),(*b[:2],1.448),.034,.046,'cut')
            u=(a[0]+b[0])*.5
            v=a[1]+(.012 if j else -.012)
            k.sheet([(u-.093,v,1.374),(u,v,1.422),(u+.093,v,1.374),
                     (u,v,1.316)],'linen')
    for i in (0,8):
        for j in range(6):
            a,b=cover(i,j),cover(i,j+1)
            k.sheet([a,(*a[:2],1.198),(*b[:2],1.198),b],'oxblood')
            k.beam((*a[:2],1.205),(*b[:2],1.205),.038,.04,'honey')
    for j in (0,6):
        v=cover(0,j)[1]+(.032 if j else -.032)
        for s in (-1,1):
            k.beam((-.049,v,1.907),(-.049+s*.697,v,1.453),.054,.038,'oxblood')
            k.beam((-.049,v,1.454),(-.049+s*.396,v,1.789),.039,.033,'cut')


def tribute(k):
    k.box((-.049,.506,.192),(2.258,1.34,.321),'tar')
    k.box((-.049,.501,.351),(2.379,1.459,.11),'cut')
    k.box((-.049,.526,.908),(2.119,1.33,1.053),'oak')
    for s in (-1,1):
        for i in range(7):
            t=-1.095+i*.349
            k.box((t,.522+s*.656,.834),(.087,.131,1.101),'tar')
            k.box((t,.516+s*.718,.975),(.117,.063,.072),'cut')
        k.box((-.049,.526+s*.718,1.203),(2.294,.095,.134),'cut')
        k.box((-.049,.526+s*.721,.449),(2.279,.113,.138),'tar')
        for j in range(3):
            t=-.104+j*.419
            k.beam((-.049+s*1.069,t,.411),(-.049+s*1.086,t+.414,1.234),.082,.083,'tar')
            k.beam((-.049+s*1.075,t,1.236),(-.049+s*1.094,t+.414,.41),.066,.069,'cut')
    canopy(k)
    seal(k,-.137,-.191,.323,.872,.898,wood='tar',plate='oak',edge='cut')
    rake(k,-.137,-.941,.75,.593,.296,4,'oak','cut')
    standard(k,'steppe_nomad',(-.86,-.284,1.394),.407,.708)
    standard(k,'steppe_nomad',(.494,1.341,1.284),.466,.769,(-1.,0.))
    _tug(k,-.561,.488,1.961,.847)
    gallows(k)
    chest(k,-.912,-.932,angle=-.555)
    chest(k,.571,-.998,angle=-.529,sealed=True)
    # A travelling tally-kiosk tied to the left rail, distinct from a second vault.
    ring=roundel(-1.074,.246,10)
    courses(k,ring,[(.034,.373,None),(.171,.389,'loam'),(.247,.369,'tar'),
                    (.728,.364,'felt'),(.782,.372,'oxblood'),(.912,.365,'felt')],top=True)
    _fly(k,(-1.074,.246,1.261),ring(.394,.909),simple=True)
    standard(k,'steppe_nomad',(-1.431,.198,.788),.311,.447,(0.,-1.))


def horseshoe(k):
    """An ogee over the door, with broad alternating joints and a tile reveal."""
    def bow(i,v,d):
        a=pi*i/16
        h=.536*sin(a)+.172*(1-abs(cos(a)))
        return (.548+v)*cos(a),-.398-d,1.239+h+v*sin(a)
    for i in range(16):
        for a,b,d,m in ((0.,.076,.096,'turquoise'),(.076,.214,.053,'lime' if i%2 else 'sand')):
            face=[bow(i,a,-.101),bow(i,b,-.101),bow(i+1,b,-.101),bow(i+1,a,-.101)]
            k.extrude(face,(0.,-.114-d,0.),m)
        k.panel([bow(i,0.,.026),bow(i+1,0.,.026),(0.,-.375,1.225)],'shade')
    k.box((0.,-.461,1.263),(1.188,.163,.112),'turquoise')
    for i in range(1,16):
        k.beam((.0,-.446,1.271),bow(i,.0,.066),.021,.028,'cut')
    for i in range(8):
        a=i*pi/4
        k.beam((.094*cos(a),-.467,1.536+.094*sin(a)),
               (.207*cos(a+pi/4),-.467,1.536+.207*sin(a+pi/4)),.026,.024,'turquoise')
    k.box((0.,-.471,1.536),(.124,.046,.124),'gold')
    for s in (-1,1):
        k.box((.636*s,-.349,.767),(.195,.296,1.122),'lime')
        for h in (.246,1.179):
            k.box((.636*s,-.362,h),(.237,.346,.119),'turquoise')
        k.box((.697*s,-.371,1.939),(.176,.186,.307),'turquoise')
        k.box((.697*s,-.446,1.969),(.082,.072,.247),'gold')


def iwan(k):
    body=oblong(.0,.47,1.174,.741,.129)
    courses(k,body,[(.022,.144,None),(.263,.128,'sand'),(.471,.037,'lime')])
    loopholes(k,body,.037,.471,1.346,[0,0,3,0,5,0,3,0],.153,.388,'sand','lime')
    courses(k,body,[(1.346,.037,None),(1.404,.081,'turquoise'),
                    (1.524,.115,'lime'),(1.699,.066,'sand')],top=True)
    ring=roundel(0.,.604,16)
    courses(k,ring,[(1.645,.722,None),(1.763,.706,'lime'),
                    (1.818,.724,'turquoise'),(2.016,.673,'sand'),
                    (2.072,.727,'lime')],top=True)
    k.dome((0.,.604,2.063),.719,.678,16,'turquoise',6)
    for a in range(0,16,2):
        for j in range(5):
            def tip(t):
                return (.728*cos(a*pi/8)*cos(t),.604+.728*sin(a*pi/8)*cos(t),
                        2.062+.691*sin(t))
            k.beam(tip(pi*j/10),tip(pi*(j+1)/10),.024,.021,'jade')
    k.drum((0.,.604,2.726),.072,.121,.113,8,'cut')
    k.drum((0.,.604,2.829),.091,.013,.215,8,'gold')
    k.box((0.,-.134,1.419),(1.689,.444,1.437),'sand')
    k.box((0.,-.146,2.144),(1.812,.536,.113),'turquoise')
    k.box((0.,-.127,2.233),(1.87,.592,.077),'plaster')
    for j in range(-3,4):
        k.box((j*.257,-.14,2.338),(.149,.327,.154),'lime')
    for s in (-1,1):
        k.box((s*1.067,-.237,.977),(.421,.389,1.919),'lime')
        k.box((s*1.067,-.236,1.758),(.47,.428,.091),'turquoise')
        k.dome((s*1.067,-.228,1.922),.248,.174,8,'plaster',3)
        standard(k,'desert_oasis',(s*1.069,-.488,1.714),.361,.762)
        _screen(k,s*.566,1.269,1.126,.386,.461)
        for j in range(4):
            t=-.117+.38*j
            k.beam((s*1.282,t,.276),(s*1.194,t,1.385),.097,.139,'lime')
            k.box((s*1.219,t,1.332),(.174,.181,.063),'turquoise')
        k.box((s*1.172,.568,1.711),(.147,1.311,.189),'lime')
        for j in range(5):
            k.box((s*1.172,.036+.259*j,1.838),(.152,.116,.129),'plaster')
        k.box((.66*s,1.191,1.704),(1.001,.148,.21),'lime')
    for j in range(7):
        k.box((.288*(j-3),1.191,1.845),(.151,.158,.158),'sand')
    standard(k,'desert_oasis',(0.,1.367,1.571),.51,.811,(-1.,0.))
    horseshoe(k)
    seal(k,0.,-.308,.211,.971,1.032,wood='oak',plate='iron')
    rake(k,0.,-1.141,.869,.663,.199,4,'lime','chalk')
    weigh(k,.891,-1.038,angle=-.576,stone='lime',arm=.389)
    chest(k,-.946,-1.029,angle=-.318,wood='oxblood')
