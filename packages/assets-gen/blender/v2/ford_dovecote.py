"""The rent house. The dovecote is a timber cabinet on corbels, rather
than a watchtower. Street to Blender -Y, grounded inside a 2x2 lot."""
from math import cos, pi, sin

from aegis_dyers_craft import arc_door, pennon, window
from ford_botany import card
from ford_granary_goods import lathe, sack
from ford_homes_parts import chimney, jetty
from ford_spur_wood import bow


def loft(k):
    # The spandrels below the bird house grow out of the stone counting room.
    x, y = .539, -.422
    def point(i, r, z):
        theta = (i-.5)*pi/4
        return x+r*cos(theta), y+r*sin(theta), z
    courses = [(.304,.069,None),(.304,.188,'stone'),(.276,.226,'quarry'),
               (.276,.795,'lime'),(.301,.821,'tar'),(.362,.934,'cut'),
               (.377,.944,'oak'),(.377,.997,'tar'),(.345,1.009,'honey'),
               (.345,1.388,'oak'),(.393,1.409,'cut'),(.393,1.448,'oak'),
               (.353,1.458,'gold'),(.353,1.803,'cut'),(.411,1.825,'tar'),
               (.411,1.862,'oak'),(.456,1.851,'cut'),(.456,1.898,'gold'),
               (.294,1.968,'moss_tile'),(.156,2.104,'moss_tile'),
               (.041,2.292,'moss_tile')]
    last = None
    for r,z,dye in courses:
        ring = [point(i,r,z) for i in range(8)]
        if last:
            for i in range(8):
                k.panel([last[i-1],last[i],ring[i],ring[i-1]],dye)
        last = ring
    k.panel(last,'gold')
    lathe(k,x,y,2.289,[(0,.047,None),(.033,.061,'cut'),(.082,.018,'gold')],6)
    # One window below each pair of pierced nest doors. The bottom board
    # juts out as a landing shelf. Omit the two blind faces inside the house.
    for i in (-3,-2,-1,0,1,2):
        a=i*pi/4
        def face(u,v,h):
            return x+v*cos(a)-u*sin(a), y+v*sin(a)+u*cos(a), h
        def board(z, w, d, h, dye):
            k.beam(face(-w,.341,z),face(w,.341,z),d,h,dye)
        for r,z,b,t in ((.298,.802,.372,.947),(.365,1.155,.367,1.748)):
            k.beam(point(i,r,z),point(i,b,t),.041,.044,'tar')
        k.panel([face(-.088,.322,1.053),face(.088,.322,1.053),
                 face(.088,.322,1.33),face(-.088,.322,1.33)],'shade')
        k.beam(face(0,.331,1.051),face(0,.331,1.341),.017,.019,'cut')
        board(1.04,.112,.079,.03,'gold')
        board(1.518,.136,.144,.028,'oak')
        for u in (-.067,.067):
            profile = [(u-.042,1.535),(u+.042,1.535),(u+.042,1.631),
                       (u+.024,1.67),(u-.024,1.67),(u-.042,1.631)]
            k.panel([face(t,.332,z) for t,z in profile],'shade')
        if i in (-2,0):
            # Two little white birds on separate shelves, facing one another.
            side = 1 if i==-2 else -1
            tip = face(side*.074,.371,1.551)
            chin = face(-side*.046,.385,1.571)
            head = face(-side*.054,.383,1.628)
            wing = [face(side*.016,v,h) for v,h in
                    ((.346,1.567),(.379,1.533),(.411,1.567),(.379,1.597))]
            for j in range(4):
                k.panel([wing[j-1],wing[j],tip][::side],'chalk')
                k.panel([wing[j],wing[j-1],chin][::side],'linen')
            k.beam(chin,head,.046,.047,'plaster')
            k.beam(head,face(-side*.097,.396,1.601),.021,.023,'quarry')
        for r,z,b,t in ((.452,1.896,.29,1.971),(.29,1.971,.153,2.103),(.153,2.103,.039,2.292)):
            # The flashing is laid flat on the tiles, not another solid rafter.
            k.panel([point(i-.016,r,z+.009),point(i+.016,r,z+.009),
                     point(i+.016,b,t+.009),point(i-.016,b,t+.009)],'oak')
    for i in (-2,0):
        a=i*pi/4
        k.beam(point(i,.297,.472),point(i+1,.297,.472),.075,.349,'shade')
        for j in range(3):
            u=(j-1)*.071
            p=x+.317*cos(a)-u*sin(a),y+.317*sin(a)+u*cos(a)
            k.beam((*p,.296),(*p,.651),.021,.021,'oak')


def ledger(k):
    # Limewashed hall with an open street loggia. The stone footing steps
    # away at the corners so the gallery reads as timber on individual feet.
    plan=[(-.978,-.593),(-.749,-.978),(.113,-.978),(.396,-.869),
          (.766,-.837),(.978,-.562),(.978,.698),(.802,.978),
          (-.761,.978),(-.978,.754)]
    k.extrude([(x,y,0.) for x,y in plan],(0,0,.071),'sill')
    k.box((-.254,.286,.484),(1.108,.963,.829),'plaster')
    k.box((-.251,.284,.162),(1.166,1.011,.175),'stone')
    k.box((-.255,-.195,.479),(1.089,.067,.673),'tar')
    arc_door(k,-.55,-.235,.087,.318,.641)
    k.box((-.319,-.511,.855),(1.176,.743,.101),'tar')
    k.box((-.311,-.871,.881),(1.224,.074,.085),'cut')
    for x in (-.839,-.358,.169):
        k.box((x,-.786,.466),(.071,.088,.752),'oak')
        k.box((x,-.786,.126),(.126,.149,.119),'quarry')
        k.box((x,-.786,.211),(.131,.151,.051),'fossil')
        k.box((x,-.786,.731),(.105,.134,.066),'cut')
        k.beam((x,-.775,.517),(x,-.419,.815),.047,.058,'cut')
        k.box((x,-.831,1.042),(.051,.047,.343),'oak')
    for a,b in ((-.839,-.358),(-.358,.169)):
        bow(k,(a,-.787,.594),(b,-.787,.594),.168,.058,.084,trim='gold',steps=5)
    k.box((-.333,-.838,1.19),(1.113,.068,.058),'oak')
    for i in range(6):
        k.box((-.768+.164*i,-.831,1.053),(.029,.033,.249),'cut')
    for i,dye in enumerate(('linen','team','clay')):
        pennon(k,-.689+i*.274,-.88,1.216,.229,(.311,.445,.26)[i],dye,folds=4)
    k.box((-.599,-.911,.075),(.475,.129,.048),'quarry')
    # Open accounts on the sloping desk, with a little sealing wax.
    k.box((-.081,-.574,.219),(.389,.209,.288),'oak')
    k.box((-.081,-.593,.367),(.471,.284,.044),'cut')
    k.box((-.114,-.604,.396),(.231,.178,.017),'linen')
    k.box((-.053,-.651,.407),(.042,.043,.011),'madder')
    k.beam((-.208,-.521,.417),(.001,-.521,.417),.039,.041,'honey')
    sack(k,-.167,-.812,.076,.104,.259,'reed')
    sack(k,.017,-.835,.076,.084,.193,'linen')


def chamber(k):
    jetty(k,-.252,.136,1.157,1.311,.879,1.563,2.048,'plaster','slate',
          frame='oak',wing=.104,bow=.117)
    window(k,-.246,-.528,1.271,.429,.464,shutters=True)
    window(k,-.243,.805,1.236,.417,.398,'back',True)
    for y in (-.221,.465):
        window(k,-.839,y,1.235,.243,.368,'left')
    window(k,-.821,.398,.528,.29,.359,'left')
    window(k,-.248,.775,.527,.356,.327,'back')
    for s in (-1,1):
        k.box((-.252+s*.517,.74,.482),(.084,.105,.791),'oak')
        k.beam((-.252+s*.497,.778,.311),(-.252+s*.318,.778,.858),.075,.057,'oak')
        # The carved gable finials are lower than the bird house.
        b=.136+s*.772
        k.beam((-.252,b,2.078),(-.252,b,2.253),.037,.04,'cut')
        k.box((-.252,b,2.225),(.071,.063,.078),'gold')
    chimney(k,-.651,.472,2.064,.177,False)


def vine_store(k):
    # A later addition under one long swept roof on the garden side.
    k.box((.557,.428,.611),(.525,.769,1.096),'honey')
    k.box((.572,.412,.166),(.563,.797,.18),'stone')
    k.box((.571,.418,1.119),(.607,.859,.098),'oak')
    for y in (.067,.796):
        k.box((.809,y,.681),(.091,.083,1.064),'oak')
        k.panel([(.272,y,1.137),(.817,y,1.137),(.272,y,1.715)][::1 if y<.1 else -1],'plaster')
        k.beam((.281,y,1.633),(.806,y,1.13),.074,.065,'cut')
    def p(a,b):
        return .186+.735*a,-.124+1.051*b,1.859-.71*(1.42*a-.42*a*a)+.041*(2*b-1)**2
    for a,b in ((0.,.48),(.48,1.)):
        for u,v in ((0.,.5),(.5,1.)):
            ring=[p(a,u),p(b,u),p(b,v),p(a,v)]
            k.panel(ring,'moss_tile')
            k.panel([(x,y,z-.047) for x,y,z in ring[::-1]],'oak')
        k.beam(p(a,1.),p(b,1.),.061,.06,'cut')
    k.beam(p(1.,0.),p(1.,1.),.062,.08,'oak')
    window(k,.823,.446,.705,.361,.443,True)
    window(k,.576,.817,.622,.267,.388,'back')
    for t in (.17,.66):
        k.beam((.857,t,.085),(.897,t,.504),.026,.029,'tar')
        k.beam((.897,t,.504),(.869,t+.074,.989),.03,.035,'oak')
    for i in range(10):
        y=.135+i*.072
        z=.98+.073*sin(i*.88)
        card(k,(.876,y,z-.125),.184,.212,1.44,4,.016)
        if i%3==0:
            card(k,(.884,y,z-.216),.144,.166,1.05,6,.004)


def build(k):
    ledger(k)
    chamber(k)
    vine_store(k)
    loft(k)
