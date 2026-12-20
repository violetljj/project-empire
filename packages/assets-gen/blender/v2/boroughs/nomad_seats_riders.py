"""The riding academy: a crescent of shaded judges' seats overlooks a
vaulting trestle and a straw target at the open end of the training ground.
"""
from math import cos, sin, pi, tau
from nomad_rites import grass, sward
from nomad_seats_lash import chain, hem, lathe, silk, stake


def pavilion(k):
    # The ridge is slung between two forked, outward-canted lances. A narrow
    # saffron step breaks into the unbleached central panels of the fly.
    def pt(i,j):
        u,v = i/10,j/6
        p = abs(v)
        wing = abs(u)**2.54
        w = 1.216-.068*p+.103*wing
        h = 2.235+.53*wing-p*(.569+.212*wing)-.108*sin(pi*p)
        h -= .052*sin(pi*i/5)**2+.024*sin(pi*j/3)**2
        return u*w,.477+.687*v+.115*(1.-u*u),h

    for i in range(-10,10):
        for j in range(-6,6):
            t = max(j,-1-j)
            cloth = ['wine','madder','madder','madder','linen','wine'][t]
            if t == (4 if i%4 in (0,3) else 3):
                cloth = 'honey'
            k.sheet([pt(i,j),pt(i+1,j),pt(i+1,j+1),pt(i,j+1)],cloth)
    chain(k,[pt(i,0) for i in range(-10,11)],.052,'tar')
    for s in (-1,1):
        hem(k,lambda i: pt(i-10,s*6),20,.159,'indigo')
        for i in (-10,-5,0,5,10):
            chain(k,[pt(i,j*s) for j in range(7)],.022,'cut')

        x,y,z = pt(10*s,0)
        base = (s*.942,y,.426)
        stake(k,base,(x,y,z+.167),.074)
        k.beam((s*1.021,y,1.588),(s*1.089,y,2.839),.068,.073,'oak',True)
        k.beam((x,y,z-.033),(s*1.096,y,2.784),.052,.055,'cut')
        k.drum((x,y,z+.143),.06,0.,.249,7,'gold')
        for j in (-6,6):
            q = pt(10*s,j)
            stake(k,(s*1.051,q[1],.015),q,.081,'gold')
            k.beam(q,(x,y,z),.057,.069,'oak')
            k.beam((s*1.113,q[1],1.596),pt(6*s,j),.06,.071,'cut',True)
        k.beam((s*1.039,-.179,.744),(s*1.147,-.201,1.914),.073,.061,'oak')
        a = pt(10*s,-6)
        k.beam((a[0],a[1],a[2]-.076),(s*1.035,-.269,1.938),.064,.057,'tar')
        silk(k,s*1.035,-.262,1.928,.391,.684)
    # Deeply folded backdrop. No dead wall at the back of the grandstand.
    for i in range(-9,9):
        def back(a, b):
            x,y,z = pt(a,6)
            return x*(1.-.036*b),y+b*(-.093+.037*cos(a*2.71+b)),z+(.728-z)*b
        for j in range(3):
            v,w = j/3,(j+1)/3
            k.sheet([back(i,v),back(i,w),back(i+1,w),back(i+1,v)],
                    'wine' if j!=1 else 'oxblood')
    for s in (-1,1):
        k.beam((s*1.154,1.12,.641),pt(9*s,6),.071,.071,'cut',True)


def judges(k):
    # A hollow trestle carries the raised planking. The two side braces run
    # through the rail and into the eave posts.
    for x in (-1.019,-.424,.424,1.019):
        for y in (0.,.508,1.067):
            stake(k,(x*1.027,y,.017),(x,y,.706),.087,'cut')
        k.beam((x,-.071,.609),(x,1.189,.609),.126,.114,'tar')
    for y in (.038,1.066):
        for s in (-1,1):
            k.beam((s*1.034,y,.134),(s*.419,y,.631),.074,.075,'oak',True)
    for j in range(9):
        y = -.093+.148*j
        k.beam((-1.133,y,.694),(1.133,y,.694),.144,.071,'cut' if j%3 else 'oak',True)
    for j in range(2):
        y,z = .479+j*.349,.889+.19*j
        for x in (-.807,0.,.807):
            k.beam((x,y,.718),(x,y,z),.073,.118,'tar')
        k.beam((-.984,y,z),(.984,y,z),.266,.091,'cut',True)
        for x in (-.64,0.,.64):
            k.beam((x-.241,y,z+.056),(x+.241,y,z+.056),.229,.094,'indigo',True)
    for x in (-1.009,-.35,.35,1.009):
        stake(k,(x,-.079,.699),(x,-.104,1.217),.048)
    k.beam((-1.087,-.089,1.157),(1.087,-.089,1.157),.058,.062,'oak',True)
    for s in (-1,1):
        for j in range(3):
            x = s*(.363+.215*j)
            k.beam((x,-.119,.732),(x+.205*s,-.119,1.143),.028,.029,'tar')
            k.beam((x+.205*s,-.111,.732),(x,-.111,1.143),.028,.029,'cut')
    silk(k,0.,-.127,1.161,.538,.614)
    # A stair cut at the flank leaves the front open to the riders.
    for j in range(5):
        x,y,z = -1.061,-.827+.143*j,.143+.127*j
        k.beam((x-.173,y,z),(x+.191,y,z),.149,.086,'oak',True)
    for x in (-1.171,-.937):
        k.beam((x,-.871,.053),(x,-.059,.629),.092,.102,'tar')


def target(k,x,y):
    z = .661
    for dx,dy in [(-.238,-.083),(.243,-.049),(0.,.387)]:
        k.beam((x+dx,y+dy,.014),(x,y+.067,z+.376),.06,.073,'tar',True)
    k.beam((x-.266,y+.081,.483),(x+.241,y+.081,.483),.091,.088,'cut')
    lathe(k,(x,y,z),(.184,-1.,.121),
          [(-.088,.331),(-.049,.398),(.091,.398),(.126,.371),
           (.126,.311),(.126,.273),(.126,.214),(.126,.143),(.126,.061),(.139,.058)],
          ['reed','tar','cut','straw','wine','linen','indigo','linen','madder'],24)
    for i in range(3):
        a = (x+.061+.143*sin(2.9*i),y-.092,z+.131*cos(4.3*i))
        b = (a[0]+.146,a[1]-.324,a[2]+.082+.05*i)
        k.beam(a,b,.013,.018,'cut')
        k.beam(b,(b[0]-.043,b[1]+.069,b[2]-.021),.028,.044,'wine')


def trestle(k):
    # A wooden practice barrel under a high saddle. The X legs must read
    # as a trainer, not a tethered horse baked into the scene.
    x,y,z = -.373,-.78,.682
    for dx in (-.237,.212):
        for s in (-1,1):
            k.beam((x+dx,y-.238*s,.017),(x+dx,y+.116*s,z),.077,.068,'oak',True)
    lathe(k,(x,y,z),(1,0,0),
          [(-.396,.094),(-.328,.156),(-.246,.173),(.218,.174),(.307,.152),(.357,.088)],
          ['cut','iron','oak','iron','cut'],12)
    # The pad hangs over both sides. Buckles are genuinely open rings.
    def saddle(u,i):
        a = i*pi/9
        d = .198+.045*u*u
        return x+.186*u,y+d*sin(a),z+d*cos(a)+.079*u*u
    for i in range(-6,6):
        for j in range(-2,2):
            a,b = j/2,(j+1)/2
            k.sheet([saddle(a,i),saddle(b,i),saddle(b,i+1),saddle(a,i+1)],
                    'wine' if abs(i)<4 else 'honey')
    for s in (-1,1):
        k.beam((x,y+.188*s,.685),(x,y+.218*s,.386),.033,.048,'tar')
        lathe(k,(x,y+.216*s,.387),(0,s,0),
              [(-.025,.088),(.024,.088),(.024,.059),(-.025,.059)],['iron']*4,8,True)
        chain(k,[saddle(s,i) for i in range(-3,4)],.049,'cut')


def academy(k):
    judges(k)
    pavilion(k)
    trestle(k)
    target(k,.781,-.695)
    sward(k,.75,-.796,.373,.351,.028,'turf')
    grass(k,1.032,-.823,.163)
    grass(k,.526,-.609,.192)
