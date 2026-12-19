"""Open watch platforms. A ladder, a lookout, and the means to sound the alarm.

The timber silhouette must stay transparent at match scale. Avoid half-height
foundation boxes, even for the masonry cultures.
"""
from math import cos, pi, sin, tau
from watch_frontier import beam, block, cloth, pennon, side


def ladder(k, z, reach, i=0):
    def at(x, t):
        return side(i, x, .459+(reach-.459)*t, .045+(z+.047)*t)
    for s in (-1,1):
        k.beam(at(s*.106, 0.), at(s*.106, 1.), .027, .034,'cut')
    n = round(z/.124)
    for j in range(n):
        t=(j+.5)/n
        k.beam(at(-.129, t), at(.129,t), .024, .027,'oak')


def trestle(k, h, foot, neck, timber, tie, crossing=False):
    for x in (-1,1):
        for y in (-1,1):
            lo = (x*foot,y*foot,.075)
            hi = (x*neck,y*neck,h-.009)
            k.box((x*foot,y*foot,.087),(.169,.169,.13),'sill')
            k.box((x*foot,y*foot,.148),(.148,.148,.057),'quarry')
            k.beam(lo,hi,.087,.098,timber,bevel=True)
            for t in (.147,.827):
                r = foot+t*(neck-foot)
                k.box((x*r,y*r,.067+(h-.073)*t),(.104,.109,.054),tie)
            k.beam((x*(neck+.025),y*(neck+.025),h-.359),
                   (x*.381,y*.369,h-.078),.054,.071,timber)
    for i in range(4):
        block(k,i,0,foot-.023,.245,foot*2,.054,.066,'tar')
        block(k,i,0,neck,h-.088,.803,.087,.089,timber)
        if i:
            beam(k,i,(-foot+.005,foot-.054,.208),(neck,neck-.031,h-.073),.061,.057,tie)
            if crossing:
                beam(k,i,(foot-.005,foot+.009,.218),(-neck,neck+.034,h-.067),.057,.057,tie)
        else:
            for s in (-1,1):
                beam(k,i,(neck*s,neck,h-.41),(.008*s,neck,h-.085),.046,.045,tie)
    ladder(k, h, .395)


def deck(k, z, wood, trim, height, r=.342, solid=False):
    for j in range(7):
        k.box(((j-3)*.113,0,z-.028),(.111,.796,.061),'oak' if j%3 else 'cut')
    for s in (-1,1):
        for t in (-1,1):
            k.box((s*r,t*r,z+height*.5),(.061,.061,height+.035),wood)
            k.box((s*r,t*r,z+.241),(.076,.076,.047),trim)
    for i in range(4):
        block(k,i,0,.387,z,.819,.049,.074 if i%2 else .082,wood)
        if i == 0:
            # The handrails return on either side of the actual ladder.
            for s in (-1,1):
                block(k,i,s*.247,r,z+.231,.217,.061,.046,trim)
                block(k,i,s*.157,r,z+.121,.043,.048,.231,wood)
        elif solid:
            for j in range(-2,3):
                block(k,i,j*.128,r,z+.11,.124,.048,.185,wood if j%2 else 'oak')
        else:
            block(k,i,0,r,z+.106,.039,.041,.221,wood)
            block(k,i,0,r,z+.117,r*2,.029,.029,wood)
        if i:
            block(k,i,0,r,z+.231,.765,.061,.046,trim)
        for s in (-1,1):
            beam(k,i,(r*s,r,z+height-.203),((r-.142)*s,r,z+height-.021),.034,.037,trim)
        block(k,i,0,r,z+height,.798,.073,.066 if i%2 else .074,wood)


def signal_bell(k,x,y,z,r):
    # Hollow bell, dark clapper and an eye carried by a timber peg.
    def ring(a,b):
        return [(x+r*a*cos(j*tau/9),y+r*a*sin(j*tau/9),z-b*r) for j in range(9)]
    profile=[(.142,.0),(.331,.148),(.607,.238),(.718,1.02),(1.,1.37),
             (1.,1.51),(.902,1.51),(.61,1.15)]
    for (a,b),(c,d) in zip(profile,profile[1:]):
        k.join(ring(c,d),ring(a,b),'gold' if b<1.37 else 'cut')
    k.drum((x,y,z-1.57*r),.018,.013,r*1.59,5,'iron')
    k.drum((x,y,z-1.76*r),.024,.026,r*.3,7,'gold')


def bellhouse(k):
    z=1.145
    trestle(k,z,.348,.241,'tar','cut',crossing=True)
    deck(k,z,'oak','cut',.516)
    k.roof((0,0,z+.524), .901,.838,.35,'slate','tar',hip=.187,sweep=.046,axis='y')
    for s in (-1,1):
        k.beam((0,s*.327,z+.493),(0,s*.181,z+.884),.053,.046,'oak')
    k.beam((0,-.368,z+.51),(0,.368,z+.51),.061,.072,'tar')
    signal_bell(k,0,-.269,z+.49,.113)
    for s in (-1,1):
        k.beam((s*.378,-.376,z+.565),(0,-.214,z+.908),.034,.031,'honey')
    cloth(k,3,z+.216,.426,.39,.474,'shield','linen',crest='west_europe')
    pennon(k,0,-.181,z+.978,.363,.184)


def perch(k):
    # A tensioned lookout for the khanate. Three leaning masts lash to a collar.
    z=1.184
    for i in range(3):
        a=i*tau/3+.59
        def at(t,h):
            return (t*cos(a), t*sin(a), h)
        k.drum(at(.424,.034),.082,.069,.129,6,'sill')
        k.beam(at(.424,.065),at(.168,z),.092,.095,'oak')
        k.beam(at(.092,.955),at(.367,z-.053),.058,.053,'tar')
        k.beam(at(.449,.08),at(.37,z+.491),.018,.019,'straw')
        k.beam(at(.398,.047),at(.455,.244),.049,.05,'cut')
    k.drum((0,0,z-.174),.219,.23,.071,10,'cut')
    k.drum((0,0,z-.114),.406,.445,.092,12,'tar')
    k.drum((0,0,z-.023),.456,.461,.052,12,'cut')
    for j in range(12):
        if j in (8,9):
            continue
        a,b=j*pi/6,(j+1)*pi/6
        k.sheet([(.406*cos(a),.406*sin(a),z),(.406*cos(b),.406*sin(b),z),
                 (.414*cos(b),.414*sin(b),z+.18),(.414*cos(a),.414*sin(a),z+.18)],'felt')
        k.beam((.414*cos(a),.414*sin(a),z+.18),(.414*cos(b),.414*sin(b),z+.18),.029,.045,'madder')
    ladder(k,z,.442)
    from steppe_nomad import _fly
    hem=[]
    for j in range(6):
        a=tau*j/6
        c,s=cos(a),sin(a)
        k.beam((.369*c,.369*s,z),(.471*c,.471*s,z+.553),.045,.045,'oak')
        hem.append((.471*c,.471*s,z+.537))
    _fly(k,(-.033,.02,z+.787),hem,braid='madder',simple=True)
    cloth(k,3,z+.173,.453,.32,.481,'fork',crest='steppe_nomad')
    pennon(k,-.033,.02,z+.911,.32,.143)


def drumstand(k):
    z=1.031
    trestle(k,z,.339,.287,'oxblood','tar')
    deck(k,z,'oxblood','gold',.543,r=.304)
    for i in range(4):
        for s in (-1,1):
            for j in range(2):
                block(k,i,.293*s,.341,z+.464+.056*j,.115+j*.095,.167,.046 if i%2 else .054,'cut')
        block(k,i,0,.324,z+.327,.644,.031,.034,'oxblood')
    k.roof((0,0,z+.55),.895,.861,.294,'moss_tile','oxblood',hip=.22,sweep=.152)
    # Suspended barrel drum under the eave. Axis faces down the ladder.
    for y,r,t,dye in [(-.17,.165,.103,'madder'),(-.269,.147,.03,'honey'),(-.298,.13,.013,'linen')]:
        k.extrude([(r*cos(j*tau/10),y,z+.352+r*sin(j*tau/10)) for j in range(10)],(0,-t,0),dye)
    k.box((0,-.186,z+.182),(.319,.238,.104),'tar')
    for s in (-1,1):
        k.beam((s*.205,0,z+.899),(s*.292,0,z+1.047),.048,.043,'gold')
        k.beam((s*.306,0,z+.482),(s*.181,0,z+.943),.047,.053,'oxblood')
    cloth(k,3,z+.232,.417,.34,.512,'step',crest='east_asia')
    for x in (-.228,.228):
        cloth(k,0,z+.203,.423,.109,.383,'taper',x=x)


def awning(k):
    z=.974
    trestle(k,z,.348,.257,'oak','cut')
    # An open, oblique sail tied at four unequal poles. The lee corner dips.
    def pt(u,v,drop=0):
        x,y=.422*u,.395*v
        return x,y,z+.674+.091*v-.078*u-.147*(1.-u*u)+.085*u*v-.069*(1-v*v)-drop
    for i in range(4):
        if i:
            block(k,i,0,.346,z+.152,.717,.043,.249,'cut')
            block(k,i,0,.346,z+.264,.806,.069,.053,'tar')
        block(k,i,0,.346,z,.806,.069,.053,'tar')
    k.box((0,0,z-.022),(.793,.794,.048),'cut')
    for s in (-1,1):
        for t in (-1,1):
            end=pt(s,t)
            k.beam((s*.321,t*.313,z-.022),end,.052,.051,'tar')
            k.drum(end,.037,.011,.117,6,'honey')
            k.beam((s*.452,t*.439,z-.057),end,.014,.016,'linen')
            k.beam((s*.385,t*.379,z-.213),(s*.452,t*.439,z+.046),.041,.041,'oak')
    for j in range(8):
        a,b=-1+j/4,-.75+j/4
        for m in range(4):
            u,v=-1+m*.5,-.5+m*.5
            k.sheet([pt(a,u),pt(b,u),pt(b,v),pt(a,v)],'madder' if j in (1,6) else 'linen')
        for s in (-1,1):
            k.sheet([pt(a,s),pt(a,s,.081),pt((a+b)/2,s,.109),pt(b,s,.081),pt(b,s)],'honey')
    cloth(k,3,z+.247,.43,.42,.458,'scallop',crest='desert_oasis')
    cloth(k,1,z+.253,.415,.277,.454,'scallop')


def shieldwatch(k):
    # The sea-facing end has a round linden shield, the ridge points inland.
    z=1.044
    trestle(k,z,.354,.274,'tar','oak',crossing=True)
    deck(k,z,'tar','cut',.466,solid=True)
    k.roof((0,0,z+.468),.868,.879,.351,'reed','tar')
    for s in (-1,1):
        x=s*.411
        k.sheet([(x,-.412,z+.464),(x,.412,z+.464),(x,0,z+.803)], 'oak')
        for t in (-1,1):
            k.beam((x,t*.437,z+.437),(x,-t*.131,z+.941),.068,.054,'cut')
            k.beam((x,-t*.126,z+.928),(x,-t*.127,z+1.002),.065,.065,'tar')
        k.beam((s*.332,0,z+.818),(s*.456,0,z+.949),.074,.072,'oak')
    k.box((-.389,0,z+.149),(.077,.087,.176),'oak')
    for j,(r,tone) in enumerate(((.202,'iron'),(.174,'team'),(.061,'gold'))):
        k.extrude([(-.412-j*.019,r*cos(a*tau/12),z+.127+r*sin(a*tau/12))
                   for a in range(12)][::-1],(-.021,0.,0.),tone)
    cloth(k,1,z+.219,.419,.29,.368,'fork','linen',crest='nordic_viking')
    for x in (-.237,.237):
        cloth(k,0,z+.219,.418,.124,.359,'fork','linen',x=x)


def reeds(k):
    z=.982
    # The standing trunks project beyond the handrail, bound in pairs.
    for a in (-1,1):
        for b in (-1,1):
            x,y=a*.297,b*.297
            k.drum((x,y,.034), .115,.094,.122,6,'stone')
            k.drum((x,y,.12), .068,.042,z+.553,7,'oak')
            for h in (.25,z-.139,z+.203,z+.449):
                k.drum((x,y,h),.077,.076,.058,7,'straw')
    for i in range(4):
        for h in ((.261,z-.072,z+.178) if i else (.261,z-.072)):
            block(k,i,0,.33,h,.781,.081,.063,'tar')
        if i:
            for s in (-1,1):
                beam(k,i,(s*.29,.319,.238),(0,.341,z-.106),.056,.045,'cut')
            block(k,i,0,.324,z+.102,.582,.033,.139,'jade')
    ladder(k,z,.397)
    k.box((0,0,z),(.833,.836,.078),'cut')
    k.roof((0,0,z+.511),.889,.872,.457,'reed','oak',hip=.263)
    for j in range(-2,3):
        x=j*.11
        k.beam((x*.64,0,z+.927),(x,.034,z+1.158-.065*abs(j)),.066,.045,'turquoise')
        k.box((x,.034,z+1.148-.065*abs(j)),(.079,.057,.057),'gold')
    for i in (1,3):
        cloth(k,i,z+.19,.421,.317,.409,'step','straw',crest='meso_sun')


def signal(k):
    z=1.037
    trestle(k,z,.321,.271,'oak','oxblood')
    deck(k,z,'tar','cut',.486,r=.299)
    for i in range(4):
        for s in (-1,1):
            block(k,i,s*.295,.282,z+.433,.127,.117,.066,'fossil')
            beam(k,i,(s*.299,.302,z+.276),(s*.154,.302,z+.454),.061,.061,'brick')
    k.roof((0,0,z+.499),.879,.859,.236,'terra','cut',hip=.367)
    k.drum((0,0,z+.729),.081,.033,.112,8,'copper')
    k.drum((0,0,z+.835),.03,.013,.09,7,'gold')
    k.box((0,-.268,z+.487),(.091,.159,.092),'tar')
    signal_bell(k,0,-.235,z+.471,.136)
    for i in (1,3):
        cloth(k,i,z+.222,.423,.329,.424,'taper',crest='byzantine_med')


def iron(k):
    # Incendiary warning basket and a hand winch on a raked mine headframe.
    z=1.247
    for s in (-1,1):
        for t in (-1,1):
            x,y=s*.32,t*.356
            k.box((x,y,.129),(.178,.191,.198),'brick')
            k.beam((x,y,.189),(s*.302,t*.154,z-.01),.089,.099,'iron')
            k.box((x,y,.231),(.147,.171,.054),'cut')
        k.beam((s*.304,-.351,.257),(s*.309,.201,z-.026),.062,.056,'oak')
        k.beam((s*.304,.351,.257),(s*.309,-.201,z-.026),.062,.056,'oak')
        k.beam((s*.304,-.263,.578),(s*.304,.273,.578),.059,.055,'gold')
        k.box((s*.301,.014,z-.031),(.103,.819,.127),'tar')
        k.box((s*.325,.201,z+.216),(.07,.07,.469),'iron')
        k.beam((s*.329,-.15,z+.16),(s*.329,.201,z+.414),.042,.043,'cut')
    ladder(k,z,.389)
    k.box((0,0,z+.032),(.81,.836,.079),'oak')
    for i in (1,2,3):
        block(k,i,0,.362,z+.141,.736,.043,.148,'iron')
        block(k,i,0,.362,z+.228,.754,.058,.044 if i%2 else .051,'cut')
    k.box((0,.199,z+.418),(.851,.086,.093),'tar')
    k.drum((0,.199,z+.433),.097,.102,.062,8,'iron')
    for j in range(8):
        a=tau*j/8
        k.beam((.101*cos(a),.199+.101*sin(a),z+.471),
               (.179*cos(a),.199+.179*sin(a),z+.724),.025,.027,'iron')
    for r,h,tone in ((.125,.467,'cut'),(.143,.592,'iron'),(.197,.699,'gold')):
        k.drum((0,.199,z+h),r,r,.033,8,tone)
    for j in (-1,0,1):
        k.beam((-.112,.176+j*.047,z+.639),(.107,.201+j*.036,z+.791),.047,.047,'oak')
    k.beam((.267,.197,z+.418),(.423,-.108,z+.532),.048,.059,'oak')
    k.beam((.423,-.108,z+.53),(.423,-.108,z-.247),.016,.017,'iron')
    k.drum((.422,-.11,z-.302),.062,.071,.119,7,'cut')
    cloth(k,3,z+.203,.421,.323,.521,'fork',crest='ironforge_guild')
    for x in (-.241,.241):
        k.box((x,-.359,z+.142),(.18,.071,.182),'iron')
        cloth(k,0,z+.203,.42,.15,.421,'fork',x=x)


def outpost(k, style):
    {'west_europe':bellhouse,'steppe_nomad':perch,'east_asia':drumstand,'desert_oasis':awning,
     'nordic_viking':shieldwatch,'meso_sun':reeds,'byzantine_med':signal,'ironforge_guild':iron}[style](k)
