"""Solar precinct. The first state is a *vacant* court, not the art pilot.

Each additional tier carries the next four treads of one continuous stair.
The front edge retreats by the exact horizontal travel of the new flight.
"""
from math import cos, sin, tau

from fortress_relief import standard
from meso_sun_gardens import cascade
from meso_sun_guard import vane
from meso_sun_masons import braziers, cornice, medallion, staircase, talud
from meso_sun_stone import agave, taper


SOCK, RISE, RUN, TOE = .092, .372, .354, -1.436


def _terrace(k, i):
    floor = SOCK+RISE*i
    w = 2.692-.481*i
    front, rear = TOE+RUN*(i+1)-.014, 1.347-.168*i
    y, d = (front+rear)*.5, rear-front
    # One running bond, then a receding plaster shoulder under the coping.
    talud(k,0,y,floor,w,d,.193,.058,bands=1,pitch=.398)
    taper(k,0,y,floor+.189,w-.109,d-.109,.1,'lime',.037,.081)
    cornice(k,0,y,floor+.271,w-.067,d-.067,.101,'chalk','stone','brick')
    for side in (-1,1):
        # Stone stops frame the flight; the ochre follows the cut, not a rail.
        edge = side*(w*.25+.239)
        if i<3:
            taper(k,edge,front+.069,floor+.109,.141,.137,.211,'quarry',.012,.023)
            k.box((edge,front-.002,floor+.235),(.072,.032,.081),'clay')
            k.box((edge,front-.022,floor+.251),(.032,.017,.038),'gold')
        # Interrupt the drip line at the corners with inset mineral keys.
        for u in (-1,1):
            j = y+u*(d*.5-.22)
            k.box(((w*.5-.036)*side,j,floor+.331),(.037,.209,.042),'sill')
            k.box(((w*.5-.013)*side,j,floor+.337),(.019,.108,.054),'copper')


def _foundation(k):
    taper(k,0,.044,.027,2.866,2.764,.083,'sill',.024,.173)
    taper(k,0,.053,.091,2.841,2.718,.051,'stone',.027,.138)
    taper(k,0,-1.331,.027,1.138,.29,.067,'quarry',.016,.057)
    for s in (-1,1):
        # Chipped catch basins at the two feet of the stair. The copings
        # project over the water, not a turquoise strip painted on the wall.
        x = s*.724
        taper(k,x,-1.213,.091,.444,.366,.114,'stone',.029,.071)
        taper(k,x,-1.214,.203,.415,.333,.037,'quarry',-.012,.061)
        taper(k,x,-1.224,.24,.323,.224,.003,'sill',.009,.047)
        taper(k,x,-1.208,.243,.291,.183,.006,'copper',.006,.044)
        agave(k,s*1.081,-1.213,.131,.149)
    # The little flag belongs to the precinct, not to the shrine.
    for x in (-1.113,-.864):
        k.beam((x,-1.187,.109),(x,-1.191,.632),.041,.048,'oak')
        k.drum((x,-1.191,.63),.038,.022,.049,6,'gold')
    standard(k,'meso_sun',(-.989,-1.237,.602),.374,.402)


def _drain(k, s, z):
    """A recessed rain channel and broken flagstones run along the platform."""
    x = s*1.136
    for i in range(6):
        y = -.74+i*.352
        w = .186+.023*sin(i)
        h = .024+.012*cos(i*5)
        taper(k,x,y,z-.003,w,.349,h,'stone' if i%3 else 'quarry',.012,.024)
        if i not in (0,4):
            k.box((x,y,z+h),(.039,.349,.007),'sill')
        if i == 3:
            k.box((x,y,z+h+.002),(.028,.237,.005),'copper')
    agave(k,x,.942,z,.112)


def _calendar_floor(k, z):
    """Incised quarter arcs with an open, unoccupied centre."""
    def mark(a,r,h):
        return cos(a)*r, .117+sin(a)*r, z+h

    # Shallow dressed flagstones sit around and just below the brass path.
    # Its centre remains clear: the first tier must not have an altar.
    for i in range(24):
        a,b = tau*(i+.017)/24,tau*(i+.982)/24
        h = .023+.006*sin(i*5)
        def lip(t):
            return .947/max(abs(cos(t)),abs(sin(t)))

        for r0,r1,d0,d1 in [(.823,.823,lip(a),lip(b)),(.257,.257,.616,.616)]:
            low = [mark(a,r0,0.),mark(a,d0,0.),mark(b,d1,0.),mark(b,r1,0.)]
            high = [mark(a+.009,r0+.009,h),mark(a+.008,d0-.012,h),
                    mark(b-.007,d1-.01,h),mark(b-.009,r1+.011,h)]
            k.join(low,high,'sill')
            k.panel(high,'quarry' if i%6 else 'stone')
    for i in range(32):
        a,b = tau*(i+.067)/32,tau*(i+.941)/32
        for r,w,m in [(.782,.039,'sill'),(.619,.032,'stone')]:
            k.panel([mark(a,r,.002),mark(a,r+w,.002),
                     mark(b,r+w,.002),mark(b,r,.002)],m)
        if not i%2:
            angle = tau*i/32
            k.panel([mark(angle+.058,.718,.007), mark(angle,.659,.007),
                     mark(angle-.058,.718,.007),
                     mark(angle,.783,.007)],'brick' if i%8 else 'gold')
    for s in (-1,1):
        _drain(k,s,z)


def _altar(k,z):
    # The standalone illustration only. Stage one stays completely bare.
    taper(k,0,.231,z,.809,.654,.144,'stone',.058,.079)
    taper(k,0,.231,z+.14,.63,.502,.074,'brick',-.038,.052)
    cornice(k,0,.231,z+.214,.817,.641,.081,'quarry','stone','oak')
    medallion(k,0,-.092,z+.174,.092)


def _shrine(k,z,stage):
    y = .422
    taper(k,0,.711,z,.701,.148,.507,'sill',.019)
    k.door(0,.622,z,.423,.393)
    for sign in (-1,1):
        x = sign*.358
        taper(k,x,y,z,.235,.65,.129,'stone',.028,.044)
        taper(k,x,y,z+.124,.176,.593,.289,'lime',.017,.021)
        taper(k,x,y,z+.412,.16,.561,.107,'stone',-.041,.021)
        k.beam((x,.111,z+.163),(x,.134,z+.401),.073,.05,'brick')
        k.beam((x,.173,z+.322),(x*.53,.173,z+.516),.109,.121,'stone')
    cornice(k,0,y,z+.502,1.14,.814,.151,'quarry','stone','oak')
    # Two shallow, recessed scrolls become a pierced comb at later stages.
    for s in (-1,1):
        taper(k,s*.231,y,z+.641,.237,.386,.104,'stone',.033,.029)
        k.beam((s*.264,y,z+.693),(s*.154,y,z+.826),.267,.097,
               'quarry',bevel=True)
        if stage>=3:
            k.beam((s*.419,y,z+.657),(s*.324,y,z+.864),
                   .174,.091,'stone',bevel=True)
            taper(k,s*.299,y,z+.843,.261,.236,.068,'quarry',.017,.031)
    if stage>2:
        taper(k,0,y,z+.65,.269,.364,.272,'sill',.032,.032)
        taper(k,0,y,z+.902,.429,.364,.081,'quarry',.021,.031)
        medallion(k,0,.018,z+.603,.143,'copper')
    if stage==4:
        for s in (-1,1):
            braziers(k,s*.671,-.165,z-RISE,.099)
            vane(k,(s*.083,.436,z+.954),(s*.166,.492,z+1.143),.119,True)
            vane(k,(s*.257,.433,z+.852),(s*.379,.484,z+1.066),.125)
    elif stage==2:
        # The broadest landing shows the dressed path to the ritual door.
        for i in range(3):
            taper(k,0,-.536+.214*i,z-.006,.667,.208,.026,
                  'quarry' if i!=1 else 'stone',.009,.021)
        for s in (-1,1):
            k.drum((s*.728,-.248,z),.123,.155,.084,9,'stone')
            k.drum((s*.728,-.248,z+.084),.126,.119,.006,9,'copper')


def precinct(k,variant):
    stage = 1 if not variant else ('stage1','stage2','stage3','stage4').index(variant)+1
    _foundation(k)
    for i in range(stage):
        _terrace(k,i)
    top = SOCK+RISE*stage
    staircase(k,0,TOE,SOCK,.654,RUN*stage,RISE*stage,4*stage,.139)
    # Repeated ochre keys follow the *actual* pitch. The clear central
    # strip, not painted yellow rails, leads up to the landing.
    for side in (-1,1):
        x = .3965*side
        for j in range(2*stage):
            m = .25+j*.5
            k.beam((x,TOE+(m-.087)*RUN,SOCK+.151+(m-.087)*RISE),
                   (x,TOE+(m+.087)*RUN,SOCK+.151+(m+.087)*RISE),
                   .056,.019,'gold' if j%2 else 'sill')
    if stage == 1:
        _calendar_floor(k,top)
        if not variant:
            _altar(k,top)
    else:
        for s in (-1,1):
            _drain(k,s,SOCK+RISE)
        cascade(k,1.303,.954,SOCK+RISE,.149,(1,0))
        cascade(k,-1.303,-.243,SOCK+RISE,.137,(-1,0))
        _shrine(k,top,stage)
