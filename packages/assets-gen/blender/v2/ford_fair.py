"""Street furniture of the mill race. Awnings and wares share the town atlas."""
from math import cos, sin, tau
from ford_river_kit import lathe


def trestle(k, x, y, w, d, top):
    k.box((x,y,top-.032),(w,d,.064),'cut')
    for s in (-1,1):
        u=x+s*w*.389
        k.box((u,y,(top-.047)*.5),(.064,d*.79,top-.047),'oak')
    k.box((x,y,top*.32),(w+.039,.07,.071),'tar')


def sail(k,x,y,w,d,h,paints,rake=0.,fold=.09):
    # Tensioned rear corners; a lower, scalloped free hem faces the street.
    # Stitch the panels on the bias where the bread seller patched the cloth.
    n=len(paints)
    def p(i,t):
        u=i/n
        v=sin(t*tau*.5)
        bow=sin(u*tau*.5)
        return (x+w*(u-.5)+(t-.5)*rake*bow,
                y+d*(t-.5)-.039*bow*(1-t),
                h-.27*(1-t)-.076*v-fold*bow+.012*cos(i*2.19))
    for i,paint in enumerate(paints):
        for a,b in [(0,.28),(.28,.67),(.67,1)]:
            face=[p(i,a),p(i+1,a),p(i+1,b),p(i,b)]
            k.panel(face,paint)
            k.panel(face[::-1],paint)
        a,b=p(i,0),p(i+1,0)
        def tip(t,drop):
            return (a[0]*(1-t)+b[0]*t,a[1]*(1-t)+b[1]*t-.014,a[2]*(1-t)+b[2]*t-drop)
        k.panel([a,tip(.02,.075),tip(.51,.142),tip(.98,.075),b],paint)
        k.panel([tip(.02,.075),tip(.02,.097),tip(.51,.164),tip(.98,.097),
                 tip(.98,.075),tip(.51,.142)],'honey')
    for s in (-1,1):
        u=x+s*(w*.5-.041)
        for t in (0,1):
            v=y+(t-.5)*(d-.081)
            z=h-.27*(1-t)
            k.beam((u-s*.028,v,0),(u,v,z+.036),.053,.053,'oak')
            k.box((u,v,z+.031),(.069,.069,.052),'cut')
        k.beam((u,y-d*.5,h-.294),(u,y+d*.5,h-.027),.039,.052,'cut')
    k.beam((x-w*.5,y+d*.47,h-.077),(x+w*.5,y+d*.47,h-.077),.049,.049,'tar')


def basket(k,x,y,s,fill):
    lathe(k,x,y,0,[(.131*s,0),(.182*s,.238*s),(.195*s,.246*s),
                   (.191*s,.274*s),(.16*s,.274*s)],['reed','cut','oak','sand'],8)
    k.panel([(x+.165*s*cos(i*tau/8),y+.165*s*sin(i*tau/8),.267*s) for i in range(8)],fill)


def heap(k,x,y,z,r,tint,stretch=1.):
    skirt=[(x+r*stretch*cos(i*tau/6),y+r*sin(i*tau/6),z) for i in range(6)]
    high=[(x+.48*r*stretch*cos(i*tau/6),y+.48*r*sin(i*tau/6),z+.81*r) for i in range(6)]
    for j in range(6):
        k.panel([skirt[j-1],skirt[j],high[j],high[j-1]],tint)
    k.panel(high,tint)


def oven(k):
    sail(k,-.333,.056,1.524,.836,1.234,
         ['madder','linen','clay','linen','madder','linen','oxblood'],.268)
    trestle(k,-.336,-.108,1.276,.388,.43)
    for i in range(5):
        x=-.799+.232*i
        for j in range(2):
            y=-.182+.168*j
            heap(k,x,y,.428,.083,('straw','reed','honey')[(i+j)%3],1.308)
            k.beam((x-.043,y-.029,.493),(x+.033,y+.022,.493),.022,.009,'linen')
    # Flour cloth left hanging off the far end of the bench.
    trestle(k,.801,-.35,.707,.208,.283)
    k.box((.997,-.354,.297),(.185,.237,.03),'linen')
    k.box((.997,-.468,.214),(.185,.021,.171),'linen')
    k.box((.998,-.481,.158),(.185,.009,.022),'madder')
    basket(k,.667,.137,1.,'sand')
    for j in range(4):
        x=.581+.057*j
        k.beam((x,.11,.25),(x+.052*(j-2),.152+.037*cos(j),.52+.055*sin(j*2)),
               .053,.061,'straw' if j!=2 else 'honey',True)
    basket(k,.992,.231,.714,'linen')
    # A peel propped against the foot of the stall.
    k.beam((.493,-.127,.044),(.348,.05,.812),.03,.031,'cut')
    k.beam((.517,-.15,.026),(.465,-.066,.243),.146,.026,'oak',True)


def fish(k):
    sail(k,-.476,.047,1.286,.808,1.206,['slate','copper','linen','copper','slate'])
    trestle(k,-.488,-.115,1.108,.42,.387)
    for i in range(6):
        x=-.92+.167*i
        k.beam((x,-.056,.418),(x+.032,-.192,.418),.078,.064,
               'copper' if i%2 else 'stone',True)
        k.panel([(x,-.17,.423),(x+.075,-.28,.399),(x-.031,-.29,.398)][::-1],'slate')
    # Skewed drying rack: a sun-bleached net drapes behind the catch.
    for x in (.201,1.081):
        k.beam((x,.051,.004),(x,.207,1.003),.048,.049,'oak')
        k.beam((x,-.239,.008),(x,.184,.848),.032,.034,'cut')
    k.beam((.113,.156,.891),(1.164,.156,.936),.041,.043,'tar')
    def knot(u,v):
        return .205+.877*u,.402-.238*v-.06*sin(u*tau*.5),.062+.834*v-.064*sin(u*tau*.5)
    for j in range(9):
        u=j/8
        k.beam(knot(u,.04),knot(u,1),.012,.013,'cut')
    for i in range(7):
        v=.081+i*.153
        for a,b in [(0,.5),(.5,1)]:
            k.beam(knot(a,v),knot(b,v),.013,.013,'reed')
    for i in range(5):
        x=.319+.158*i
        h=.878+.008*i
        z=h-.294-.086*sin(i*1.876)
        k.beam((x,.143,h+.036),(x,.096,h-.109),.013,.015,'tar')
        k.panel([(x-.048,.102,h-.056),(x,.09,h-.147),(x+.049,.102,h-.056)],'oak')
        k.extrude([(x,.099,z),(x+.056,.099,z+.123),(x,.099,h-.104),
                   (x-.053,.099,z+.122)],(0,-.054,.019),'stone' if i%2 else 'copper')
        k.panel([(x,.042,z+.03),(x+.023,.042,z+.138),(x,.042,h-.101)],'linen')
    basket(k,.435,-.301,.908,'slate')
    basket(k,.718,-.226,.646,'tar')


def fair(k):
    # Matched set of pitches: indigo dye rolls under tall canvas, fruit
    # spilling from the lower orchard stall. Keep the counters in sunlight.
    sail(k,-.779,.102,1.799,.985,1.438,
         ['indigo','linen','bluecloth','indigo','bluecloth','linen','indigo'],.037,.135)
    sail(k,.932,.011,1.461,.971,1.264,
         ['reed','linen','linen','linen','reed'],-.089,.069)
    trestle(k,-.775,-.276,1.585,.457,.476)
    trestle(k,.941,-.34,1.225,.443,.412)
    for i,tone in enumerate(['madder','honey','jade','indigo','herb']):
        x=-1.369+.293*i
        k.beam((x,-.124,.551),(x,-.479,.551),.202,.165,tone,True)
        low=.089+.119*(i%3)
        k.box((x,-.519,(low+.55)/2),(.199,.022,.55-low),tone)
        k.box((x,-.535,low+.048),(.206,.012,.029),'linen')
    for i,tone in enumerate(['madder','sage','straw']):
        x=.555+.389*i
        k.box((x,-.337,.465),(.375,.401,.119),'oak')
        k.box((x,-.542,.498),(.379,.028,.065),'cut')
        for j in (-1,1):
            for s in (-1,1):
                heap(k,x+s*.084,-.345+j*.086,.517,.096,tone)
        heap(k,x,-.36,.574,.093,'honey' if i==2 else tone)
    basket(k,.173,-.438,.886,'sage')
    heap(k,.175,-.427,.231,.116,'leaf')


def furnish(emit):
    for name,fn in [('fish-row',fish),('oven-row',oven),('fair-row',fair)]:
        emit('fair',name,fn)
