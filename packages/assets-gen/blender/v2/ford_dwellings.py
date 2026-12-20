"""Hearthford's cutlers' lane and wine steps. Z up, street towards -Y."""
from math import cos, pi, sin
from aegis_dyers_craft import arc_door, window
from ford_botany import card
from ford_granary_goods import barrel
from ford_homes_parts import chimney, pots
from ford_spur_wood import banner


def tiles(k, points, dye, depth=.048):
    # Thin slate or sheet copper, dark soffit. No buried box faces.
    a,b,c=points[:3]
    if (b[0]-a[0])*(c[1]-a[1]) < (c[0]-a[0])*(b[1]-a[1]):
        points=points[::-1]
    k.panel(points,dye)
    k.panel([(x,y,z-depth) for x,y,z in points[::-1]],'tar')


def portal(k,x,y):
    arc_door(k,x,y,.068,.315,.648)
    for i,h in enumerate([.091,.055]):
        k.box((x,y-.097-i*.111,h/2),(.529+.086*i,.122,h),'quarry' if i else 'fossil')


def hips(k):
    # Half hips clip the ridge back at both ends. The triangular end
    # slopes shed water above a short half-timbered gable and oriel.
    def point(u,t):
        r=abs(t)
        depth=.818-.316*max(0.,1.-r/.432)
        return .782*t,.063+depth*u,1.451+.745*(1.-r)+.048*u*u+.04*r*r
    stops=(-1.,-.72,-.432,0.,.432,.72,1.)
    for a,b in zip(stops,stops[1:]):
        for c,d in [(-1.,-.36),(-.36,.29),(.29,1.)]:
            tiles(k,[point(c,a),point(c,b),point(d,b),point(d,a)],'slate')
    for s in (-1,1):
        peak=point(s,0.)
        lo,hi=point(s,-.432),point(s,.432)
        tiles(k,[lo,hi,peak],'slate')
        k.beam(lo,hi,.052,.061,'cut')
        for sign in (-1,1):
            for a,b in [(.432,.72),(.72,1.)]:
                k.beam(point(s,a*sign),point(s,b*sign),.058,.062,'oak')
            k.beam(peak,point(s,.432*sign),.058,.061,'cut')
        for a,b in [(-1.,-.36),(-.36,.29),(.29,1.)]:
            k.beam(point(a,s),point(b,s),.058,.072,'oak')
        k.beam(point(0.,0.),peak,.089,.082,'cut')
    k.box((0,.063,1.669),(.662,1.391,.364),'plaster')
    for s in (-1,1):
        y=.063+s*.711
        for side in (-1,1):
            a,b=side*.633,side*.32
            k.panel([(a,y,1.488),(b,y,1.488),(b,y,1.856)][::s*side],'plaster')
            k.beam((a,y,1.488),(b,y,1.836),.052,.053,'oak')
            k.box((b,y,1.667),(.058,.062,.393),'tar')
        window(k,0,y,1.662,.231,.193,'back' if s>0 else False)


def bay(k):
    # A single cantilever turns the front-right corner. The three light
    # faces have their own transoms, cills and inset diamond leadwork.
    path=[(.037,-.568),(.082,-.749),(.219,-.874),(.519,-.874),
          (.721,-.688),(.721,-.413),(.593,-.308)]
    for i,((x,y),(u,v)) in enumerate(zip(path,path[1:])):
        def p(t,z,projection=0.):
            length=((u-x)**2+(v-y)**2)**.5
            return (x+(u-x)*t+(v-y)*projection/length,
                    y+(v-y)*t-(u-x)*projection/length,z)
        for floor,top,dye in [(.824,1.021,'plaster'),(1.021,1.404,'shade')]:
            k.panel([p(0,floor),p(1,floor),p(1,top),p(0,top)],dye)
        k.box(p(0,1.129),(.045,.044,.618),'tar')
        for z,w,h,dye in [(.838,.071,.092,'oak'),(1.017,.063,.051,'cut'),
                          (1.282,.022,.019,'gold'),(1.407,.071,.073,'oak')]:
            k.beam(p(0,z,.009),p(1,z,.009),w,h,dye)
        if 1<=i<=4:
            k.beam(p(.5,1.024,.008),p(.5,1.406,.008),.029,.027,'cut')
            for a,b in [(.067,.5),(.5,.933)]:
                k.beam(p(a,1.04,.012),p(b,1.275,.012),.011,.011,'reed')
                k.beam(p(b,1.04,.012),p(a,1.275,.012),.011,.011,'reed')
        roof=[p(0,1.444,.038),p(1,1.444,.038),(.423,-.488,1.811)]
        tiles(k,roof,'moss_tile')
        k.beam(roof[0],roof[2],.036,.03,'cut')
    k.panel([(x,y,.828) for x,y in path[::-1]],'oak')
    for x in [.147,.52]:
        k.beam((x,-.533,.511),(x,-.811,.832),.069,.069,'cut')
    pots(k,.361,-.906,1.007,.41,6)
    pots(k,.728,-.534,.981,.302,7,True)


def oriel(k):
    k.box((0,.066,.444),(1.136,1.242,.83),'lime')
    k.box((0,.066,.137),(1.183,1.276,.231),'sill')
    portal(k,-.271,-.564)
    k.box((0,.063,1.174),(1.239,1.39,.708),'plaster')
    for z,dye in [(.821,'oak'),(1.501,'tar')]:
        k.box((0,.063,z),(1.318,1.465,.088),dye)
    for s in (-1,1):
        for t in (-1,1):
            k.box((s*.545,.066+t*.594,.489),(.092,.103,.764),'oak')
            k.box((s*.594,.063+t*.677,1.167),(.084,.076,.691),'tar')
            k.beam((s*.612,.063+t*.657,.859),(s*.612,.063+t*.321,1.466),.058,.06,'oak')
            k.beam((s*.542,.066+t*.531,.562),(s*.612,.066+t*.676,.816),.054,.062,'cut')
        window(k,s*.625,.149,1.192,.329,.342,True if s>0 else 'left',True)
        window(k,s*.569,.212,.523,.302,.326,True if s>0 else 'left')
        k.beam((s*.589,.763,.868),(s*.24,.763,1.455),.062,.066,'oak')
    window(k,-.283,-.647,1.156,.293,.353,shutters=True)
    window(k,.019,.766,1.134,.437,.341,'back')
    window(k,.235,-.566,.467,.34,.279)
    hips(k)
    bay(k)
    chimney(k,-.43,.397,2.364,.23,False)
    # Iron bracket fixed to the corner post above the stone steps.
    k.beam((-.558,-.627,.978),(-.558,-.913,.99),.034,.039,'oak')
    banner(k,-.571,-.853,.978,.194,.394)
    # The flower heads are cutout cards; keep even their transparent
    # corners off the apron so they cannot move the exported origin.
    k.verts[:]=[(x,min(y,0.)*.923+max(0.,y),z) for x,y,z in k.verts]


def vintner(k):
    # Narrow high house at the left rear. A low red tiled pressing shed
    # and green pentice step down in succession towards the barrels.
    x=-.366
    k.box((x,.157,.686),(.654,1.239,1.332),'honey')
    k.box((x,.157,.133),(.682,1.274,.216),'quarry')
    portal(k,x,-.474)
    for z in [.802,1.302]:
        k.box((x,.157,z),(.714,1.293,.091),'oak')
    for side in (-1,1):
        y=.157+.621*side
        for dx in [-.29,.29]:
            k.box((x+dx,y,.707),(.086,.076,1.277),'tar')
            k.beam((x+dx,y,1.307),(x,y,1.858),.066,.068,'oak')
        k.panel([(x-.33,y,1.315),(x+.33,y,1.315),(x,y,1.912)][::-side],'lime')
        window(k,x,y,1.065,.317,.298,'back' if side>0 else False,True)
        window(k,x,y,1.467,.163,.183,'back' if side>0 else False)
        window(k,-.704,.49*side+.157,.492,.228,.29,'left')
    for y in (-.107,.413):
        window(k,-.698,y,1.043,.239,.282,'left')
    def roof(t,s):
        return x+s*.416,.157+t*.731,1.929-.71*abs(s)+.096*s*s+.062*t*t
    for a,b in [(-1.,0.),(0.,1.)]:
        k.beam(roof(a,0),roof(b,0),.075,.072,'cut')
        for s in (-1,1):
            k.beam(roof(a,s),roof(b,s),.062,.071,'oak')
            for i,j in [(0.,.522),(.522,1.)]:
                tiles(k,[roof(a,s*i),roof(a,s*j),roof(b,s*j),roof(b,s*i)],'moss_tile')
                k.beam(roof(a+b,s*i),roof(a+b,s*j),.055,.061,'cut')
    chimney(k,-.189,.451,2.174,.167)
    k.box((.295,.247,.448),(.713,.919,.846),'lime')
    k.box((.295,.247,.117),(.721,.931,.201),'sill')
    k.box((.307,-.223,.868),(.676,.146,.152),'oak')
    k.box((.307,.714,.868),(.676,.113,.137),'oak')
    window(k,.643,.233,.507,.37,.327,True,True)
    window(k,.31,.703,.539,.367,.272,'back')
    for y in (-.205,.69):
        k.box((.637,y,.48),(.082,.083,.878),'oak')
        k.beam((.65,y,.481),(.277,y,.878),.066,.045,'tar')
    for u,v in [(-.09,.284),(.284,.75)]:
        def run(a,t):
            return a,.19+t*.641,1.301-.371*abs(t)+.046*t*t-.071*a
        k.beam(run(u,0),run(v,0),.077,.079,'oxblood')
        for s in [-1,1]:
            tiles(k,[run(u,0),run(u,s),run(v,s),run(v,0)],'clay')
            k.beam(run(u,s),run(v,s),.062,.068,'cut')
            if v==.75:
                k.beam(run(v,s),run(v,0),.052,.056,'oak')
                k.panel([(.651,.19,.817),(.651,.19+s*.526,.817),(.651,.19,1.256)][::s],'honey')
    # Copper runoff folds over an open timber rack. Leave the outermost
    # gallery free for the separate, dynamically chosen street vendor.
    for q in [.012,.661]:
        k.box((q,-.811,.411),(.069,.076,.813),'oak')
        k.beam((q,-.811,.543),(q,-.54,.859),.053,.048,'cut')
    k.box((.344,-.847,.767),(.768,.052,.069),'cut')
    for i in range(7):
        u=-.047+i*.111
        a,b=(u,-.328,1.021),(u,-.872,.793)
        k.beam(a,b,.034,.037,'oak')
        if i<6:
            tiles(k,[a,b,(u+.111,-.872,.793),(u+.111,-.328,1.021)],'copper')
    for j in range(4):
        k.box((.674,-.51,.318+j*.128),(.039,.594,.031),'cut')
    for i in range(5):
        k.box((.665,-.318-i*.107,.445),(.035,.031,.679),'oak')
        card(k,(.676,-.278-i*.119,.453+.171*sin(i)),.318,.33,1.513,6 if i%2 else 4)
    for i in range(8):
        card(k,(-.01+.093*i,-.885,.574+.114*sin(i)),.281,.314,.28,7 if i%3==1 else 4)
    for u,v in [(.22,-.628),(.484,-.392)]:
        start=len(k.verts)
        barrel(k,0.,0.,0.)
        k.verts[start:]=[(u+.74*x,v+.74*y,.045+.84*z) for x,y,z in k.verts[start:]]
    k.beam((-.655,-.446,1.25),(-.677,-.706,1.265),.039,.045,'oak')
    banner(k,-.684,-.621,1.261,.198,.451)


def build(k,style):
    from ford_lots import shop_plinth
    {'oriel':oriel,'vintner':vintner}[style](k)
    shop_plinth(k)
