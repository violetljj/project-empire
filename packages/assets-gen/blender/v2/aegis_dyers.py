"""East bank: the indigo house, a thatcher's cottage and the joiner."""
from math import sin,cos,pi
from aegis_dyers_craft import (arc_door,crown,flue,gable,pennon,turned,vat,window)


def corbel(k,line):
    for i,(a,b) in enumerate(zip(line,line[1:])):
        k.beam(a,b,.069,.083-i*.01,"oak")


def hoist(k):
    # The two rope loops and the hoist upright remain legible against sky.
    y=.363
    k.box((.485,y,1.728),(.069,.092,.593),"tar")
    k.beam((.454,y,1.939),(.975,y,2.041),.062,.077,"oak",True)
    k.beam((.489,y,1.651),(.792,y,2.),.049,.051,"oak")
    k.box((.936,y,2.028),(.044,.086,.102),"gold")
    x=.871
    k.beam((x,y,2.029),(x,y,1.724),.015,.015,"tar")
    turned(k,(x,y,1.464),[(.065,0),(.113,.073),(.101,.158),(.046,.207)],
           ["reed","linen","linen"],8)
    for dx,dy in ((.106,0),(-.106,0),(0,.106),(0,-.106)):
        k.beam((x,y,1.463),(x+dx,y+dy,1.568),.013,.013,"tar")
        k.beam((x+dx,y+dy,1.568),(x,y,1.755),.012,.012,"oak")


def porch(k):
    # A drying gallery, set lower than the upstairs light and loading hatch.
    for y in (-.308,.286,.805):
        k.box((.864,y,.128),(.118,.124,.256),"stone")
        k.box((.864,y,.513),(.061,.063,.548),"oak")
        k.beam((.865,y,.585),(.598,y,1.002),.048,.052,"oak")
        k.beam((.206,y,1.135),(.974,y,.792),.067,.053,"tar")
    k.box((.863,.25,.827),(.071,1.245,.069),"oak")
    for a,b in zip([-.387,.051,.457],[.051,.457,.898]):
        quad=[(.979,a,.857),(.979,b,.857),(.202,b,1.21),(.202,a,1.21)]
        k.panel(quad,"clay")
        k.panel([(a,b,c-.028) for a,b,c in quad[::-1]],"tar")
    k.beam((.975,-.393,.845),(.975,.904,.845),.043,.045,"cut")
    k.beam((.937,-.361,.753),(.937,.871,.753),.022,.022,"oak")
    for y,h,w,key in [(-.206,.447,.196,"indigo"),(.026,.316,.18,"linen"),
                      (.229,.416,.175,"team"),(.425,.36,.164,"indigo"),
                      (.684,.414,.224,"indigo")]:
        pennon(k,.937,y,.754,w,h,key,True)


def dyer(k):
    x=-.304
    # Jettied upper chamber. Ground level is pulled back enough to cast
    # the vaulted doorway into shadow beneath its curved brackets.
    k.box((x,.164,.381),(1.047,1.206,.762),"stone")
    k.box((x,.164,.122),(1.104,1.26,.244),"stone")
    k.box((x,.054,1.082),(1.112,1.53,.619),"plaster")
    k.box((x,.054,.769),(1.16,1.575,.101),"tar")
    k.box((x,.054,.819),(1.169,1.586,.032),"cut")
    k.box((x,.054,1.386),(1.166,1.576,.06),"oak")
    for s in (-1,1):
        px=x+.463*s
        k.box((px,-.461,.449),(.086,.083,.517),"tar")
        corbel(k,[(px,-.46,.409),(px,-.526,.568),
                  (px,-.602,.664),(px,-.729,.732)])
        for py in (-.695,.196,.807):
            k.box((x+.545*s,py,1.088),(.066,.07,.57),"oak")
        k.beam((x+.512*s,-.721,1.167),(x+.325*s,-.721,1.38),.047,.053,"oak")
    arc_door(k,x,-.482,.057,.35,.606)
    k.box((x,-.604,.038),(.582,.219,.076),"stone")
    k.box((x,-.753,.019),(.636,.131,.038),"stone")
    window(k,x,-.717,1.113,.468,.332,shutters=True)
    for dx in (-.12,.12):
        k.box((x+dx,-.759,1.115),(.023,.024,.306),"cut")
    k.box((x,-.789,.904),(.565,.106,.078),"oak")
    for dx in (-.161,.141):
        k.box((x+dx,-.797,.96),(.123,.079,.054),"jade")
    window(k,.256,-.369,1.105,.235,.244,True)
    window(k,-.867,.031,1.13,.26,.29,"left")
    window(k,x,.823,1.14,.287,.312,"back")
    crown(k,x,-.893,.972,2.072,.666,.754,.702,"clay")
    gable(k,x,-.729,.831,1.10,1.39,1.991,cover=(2.072,.666,.754,.702))
    flue(k,-.535,.026,1.622,2.238)
    # A cross gable, not a second complete house or scaled-down main roof.
    k.box((.155,.358,1.535),(.498,.492,.212),"plaster")
    gable(k,-.358,-.088,.406,.50,1.634,1.892,True)
    crown(k,-.358,-.147,.478,1.972,.329,.329,.388,"clay",cross=True,bow=.055)
    window(k,.406,.359,1.557,.273,.191,True)
    hoist(k)
    porch(k)
    vat(k,.465,-.587,.205,.361,"indigo")
    vat(k,.813,-.656,.132,.258,"madder")
    k.beam((.289,-.656,.394),(.633,-.487,.394),.033,.031,"oak")
    pennon(k,.483,-.803,.348,.128,.246,"indigo")
    vat(k,-.804,-.611,.111,.204,"tar")
    for px,py,w,d in [(-.514,-.90,.338,.147),(-.174,-.89,.318,.135),
                       (.137,-.773,.193,.227),(.126,-.942,.241,.082),
                       (.468,-.906,.332,.131),(.856,-.914,.252,.131)]:
        k.box((px,py,.008),(w,d,.016),"stone")




def cottage(k):
    # A broad straw roof with a much shorter hood at the foot of the
    # entrance. The silhouette is horizontal rather than another tower.
    k.box((-.03,.055,.476),(1.429,1.37,.836),"plaster")
    k.box((-.03,.055,.124),(1.525,1.456,.248),"stone")
    k.box((-.03,.055,.263),(1.476,1.422,.061),"oak")
    k.box((-.03,.055,.88),(1.515,1.438,.082),"oak")
    for y in (-.635,.745):
        for x in (-.73,-.06,.669):
            k.box((x,y,.567),(.065,.072,.575),"oak")
        for s in (-1,1):
            k.beam((.67*s,y,.48),(.412*s,y,.867),.045,.045,"oak")
    crown(k,-.055,-.925,.873,1.823,.895,.938,.891,"reed",cross=True,bow=.143)
    gable(k,-.055,-.747,.685,1.367,.88,1.711,True)
    # Tufts constitute a deep thatch line. Two split battens pin the
    # looser outer coat to the roof below the rather bowed ridge.
    for s in (-1,1):
        for reach in (.27,.77):
            y=.055+s*reach*(.895 if s==1 else .938)
            z=1.843-.891*(1.56*reach-.56*reach*reach)
            raised=.143*(1.-.45*reach)
            for a,b in zip([-.925,-.615,0.,.51],[-.615,0.,.51,.873]):
                k.beam((a,y,z+raised*abs(a/.925)**2.4),
                       (b,y,z+raised*abs(b/.925)**2.4),.023,.024,"oak")
    flue(k,.444,.313,1.069,1.997)
    arc_door(k,-.336,-.673,.071,.284,.573)
    k.box((-.335,-.788,.043),(.484,.278,.086),"stone")
    k.box((-.335,-.943,.018),(.545,.102,.036),"stone")
    for x in (-.625,-.051):
        k.box((x,-.862,.381),(.052,.052,.738),"oak")
        k.beam((x,-.868,.57),(x,-.641,.919),.044,.044,"cut")
    k.box((-.339,-.852,.736),(.669,.062,.067),"oak")
    crown(k,-.337,-.956,-.464,1.142,.379,.379,.355,"reed",bow=.033)
    window(k,.264,-.632,.562,.315,.341)
    window(k,.688,.176,.526,.387,.33,True,True)
    window(k,.691,.038,1.135,.245,.255,True)
    window(k,-.34,.747,.529,.296,.293,"back")
    k.box((.785,.153,.286),(.158,.484,.087),"oak")
    for y in (-.015,.061,.185,.281):
        k.box((.79,y,.34),(.101,.072,.069),"jade")
    # Drying pole and two modest homespun lengths; no loading jib here.
    for x in (.05,.637):
        k.box((x,-.805,.34),(.042,.043,.68),"oak")
    k.beam((.016,-.803,.629),(.672,-.803,.629),.031,.035,"cut")
    pennon(k,.198,-.806,.631,.173,.315,"team")
    pennon(k,.429,-.806,.631,.202,.384,"linen")
    vat(k,.835,-.573,.118,.241,"tar")


def joiner(k):
    # Open frame shed to the right of a narrow, steep-roofed stone shop.
    cx=-.404
    k.box((cx,.038,.647),(.936,1.483,1.208),"plaster")
    k.box((cx,.038,.169),(1.008,1.551,.338),"stone")
    for z in (.346,1.226):
        k.box((cx,.038,z),(.998,1.532,.082),"tar")
    for y in (-.698,.775):
        for x in (-.863,.049):
            k.box((x,y,.765),(.067,.087,.944),"oak")
            k.beam((x,y,.985),((x+cx)*.5,y,1.228),.056,.056,"oak")
    gable(k,cx,-.711,.787,.944,1.243,1.974,cover=(2.091,.564,.67,.854))
    crown(k,cx,-.878,.939,2.091,.564,.67,.854,"slate")
    window(k,cx,-.721,1.489,.226,.294,False,True)
    window(k,cx,.788,.698,.278,.304,"back")
    window(k,-.874,.041,.771,.296,.345,"left",True)
    flue(k,-.25,.47,1.376,2.284)
    # Paired board doors and their broad hinged leaves.
    k.box((cx,-.738,.516),(.688,.064,.914),"tar")
    for s in (-1,1):
        x=cx+s*.157
        k.box((x,-.784,.494),(.294,.05,.839),"oak")
        for z in (.184,.791):
            k.box((x,-.817,z),(.309,.026,.059),"tar")
        k.beam((x-.106*s,-.818,.186),(x+.109*s,-.818,.766),.048,.045,"cut")
        k.box((cx+s*.056,-.842,.49),(.023,.025,.063),"gold")
    k.box((cx,-.85,.042),(.798,.218,.084),"stone")
    k.box((cx,-.778,1.064),(.874,.177,.069),"oak")
    # Deep lean-to. Side and front remain open so daylight can be seen
    # behind the hand-cut lumber, not a painted grille on an opaque wall.
    for y in (-.655,.096,.783):
        k.box((.831,y,.129),(.166,.166,.258),"stone")
        k.box((.831,y,.607),(.077,.084,.759),"oak")
        k.box((.831,y,.306),(.096,.10,.035),"tar")
        corbel(k,[(.809,y,.624),(.734,y,.833),(.614,y,.983),(.439,y,1.124)])
        k.beam((.055,y,1.250),(.947,y,.896),.065,.067,"oak")
    k.box((.822,.05,.941),(.103,1.686,.086),"tar")
    for x in (.112,.83):
        k.beam((x,-.647,.686),(x,-.414,.959),.042,.057,"oak")
        k.beam((x,.754,.687),(x,.518,.959),.042,.057,"oak")
    for a,b in zip((-.779,-.31,.098,.51),(-.31,.098,.51,.898)):
        for x0,x1,z0,z1 in ((.099,.532,1.324,1.137),(.532,.981,1.137,.968)):
            quad=[(x1,a,z1),(x1,b,z1),(x0,b,z0),(x0,a,z0)]
            k.panel(quad,"slate")
            k.panel([(a,b,c-.028) for a,b,c in quad[::-1]],"tar")
    k.box((.967,.052,.944),(.047,1.699,.052),"cut")
    # Plank stock rests on two waist-height trestles. Show end grain
    # to the street, dark spacers between the three unequal lengths.
    for y in (-.393,.033):
        for side in (-1,1):
            k.beam((.406+.212*side,y,.015),(.406+.064*side,y,.377),.058,.054,"oak")
        k.box((.406,y,.372),(.545,.062,.057),"tar")
    for i in range(4):
        x=.219+.127*i
        k.box((x,-.178+.024*i,.434),(.118,1.008-.054*i,.071),"cut")
    for i in range(3):
        z=.035+.071*i
        for j in range(3):
            k.box((.421,.435+j*.099,z),(.65+.081*sin(2*i+j),.088,.065),"cut" if j%2 else "oak")
    k.beam((.019,-.693,1.111),(.036,-.883,1.105),.044,.044,"tar")
    k.beam((.027,-.866,1.107),(.541,-.866,1.103),.04,.044,"oak")
    pennon(k,.375,-.876,1.105,.223,.364,"team")
    for x in (.365,.576):
        k.box((x,-.919,.011),(.166,.128,.022),"stone")


def build(k,variant):
    (dyer,cottage,joiner)[variant](k)
