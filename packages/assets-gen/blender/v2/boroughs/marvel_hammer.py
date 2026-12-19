"""Foundry of the Flood. One water train drives the hammer below the winding loft."""
from math import cos, pi, sin, tau

from keep_stone import courses, loopholes, oblong, roundel
from marvel_crowns import ensign
from siege_fittings import axle, turn
from wheels_north import _blade, _pour, _radial, _rim


def bed(k):
    ring=oblong(.71,.204,2.419,2.973,.365)
    courses(k,ring,[(.028,.092,None),(.294,.006,'sill'),(.328,.059,'brick'),
                    (.471,.059,'stone')],top=True)
    # A low ore road under the skip, with inclined runners bedded in stone.
    k.extrude([(1.246,-3.445,.031),(1.246,-2.715,.031),(1.246,-2.715,.47),
               (1.246,-3.445,.053)],(1.366,0.,0.),'stone')
    for j in range(5):
        k.box((1.928,-2.651+j*.677,.486),(1.082,.114,.061),'oak')
    for s in (-1,1):
        u=1.928+s*.389
        k.beam((u,-3.439,.094),(u,-2.715,.534),.076,.064,'iron')
        k.box((u,-1.186,.534),(.079,3.083,.064),'iron')
        v=1.928+s*.652
        k.beam((v,-3.437,.092),(v,-2.715,.508),.13,.113,'quarry')
    for i in range(4):
        y=-1.952+i*1.427
        k.box((3.073,y,.644),(.218,.347,.601),'brick')
        k.box((3.075,y,.995),(.319,.412,.103),'quarry')
        if i:
            k.box((3.082,y-.716,.784),(.103,1.289,.121),'tar')
    # Cool tailrace passing back under the street. Leave ample air in the spokes.
    k.box((-2.51,.025,.112),(1.529,6.608,.16),'turquoise')
    for s in (-1,1):
        x=-2.51+s*.724
        k.box((x,.022,.129),(.227,6.628,.204),'sill')
        for j in range(6):
            k.box((x,-2.769+j*1.104,.274),(.249,1.063,.104),'stone' if j%2 else 'quarry')
    for i in range(13):
        y=-3.03+i*.358
        x=-2.539+sin(i*1.956)*.196
        k.panel([(x-.224,y,.197),(x+.173,y-.036,.199),(x+.087,y+.013,.217)],
                'porcelain' if i%3 else 'copper')
    for i in range(4):
        k.box((-2.459,-2.751+i*.16,.391),(1.847,.149,.129),'cut' if i%2 else 'oak')
    k.crate(-1.196,-2.354,.47,.775,.684,.538)
    for i in range(3):
        k.box((-1.426+i*.223,-2.357,1.043),(.205,.542,.116),'iron')
    k.box((-1.257,-1.866,.772),(.307,.311,.64),'tar')


def sluice(k):
    # The overshot launder strides over the rear paddles, tied into the brickwork.
    x=-2.521
    for s in (-1,1):
        u=x+s*.589
        for y in (2.029,3.107):
            k.box((u,y,.538),(.386,.387,.611),'stone')
            k.box((u,y,2.761),(.231,.244,4.037),'tar')
            for z in (.812,2.657,4.398):
                k.box((u,y,z),(.266,.283,.159),'iron')
        k.beam((u,3.037,.74),(u,2.022,2.681),.132,.145,'oak')
        k.beam((u,2.021,2.622),(u,3.109,4.379),.143,.152,'oak')
        k.beam((u,2.058,3.678),(u,1.115,4.673),.167,.185,'cut')
        k.box((u-.079*s,2.037,4.841),(.174,2.543,.377),'oak')
        k.box((u-.079*s,2.041,5.042),(.201,2.598,.063),'cut')
    for y in (2.016,3.106):
        k.box((-2.31,y,4.54),(1.879,.249,.229),'tar')
        k.box((x,y,2.674),(1.302,.173,.18),'oak')
    k.box((x,2.059,4.723),(.94,2.482,.153),'tar')
    k.box((x,2.06,4.828),(.864,2.449,.078),'turquoise')
    # Retaining head and a raised sluice gate above the incoming pool.
    k.box((x,3.291,4.901),(1.225,.103,.527),'tar')
    for s in (-1,1):
        k.box((x+s*.505,2.728,5.09),(.153,.176,.92),'tar')
    k.box((x,2.754,5.471),(1.31,.249,.149),'cut')
    k.box((x,2.738,5.242),(.943,.136,.421),'oak')
    _pour(k,x,.785,[(.876,4.852),(.631,4.836),(.427,4.713),(.302,4.51),(.227,4.319)])


def wheel(k):
    at=x,y,z=-2.515,.201,2.349
    # Broad mortised paddle boards between two iron-shod oak rims.
    for s in (-1,1):
        lip=(1.913,'iron') if s<0 else None
        _rim(k,(x+s*.352,y,z),1.64,1.999,.16,16,'cut','tar',lip)
    for j in range(16):
        a=tau*j/16
        _blade(k,at,a,[(1.729,-.21),(2.191,-.056),(2.164,.035),(1.687,-.108)],
               .783,'oak' if j%3 else 'cut')
    for j in range(8):
        a=tau*(j+.5)/8
        _blade(k,(x-.231,y,z),a,[(.326,-.129),(1.792,-.078),(1.792,.078),
               (.326,.129)],.253,'oak')
        if j%2:
            _blade(k,(x+.279,y,z),a,[(.202,-.109),(1.792,-.079),(1.792,.079),
                   (.202,.109)],.186,'tar')
        p=_radial((x-.447,y,z),a,1.824)
        k.panel([_radial(p,-tau*i/6,.081) for i in range(6)],'gold')
    axle(k,x,y,z,.943,.484,'tar',12)
    _rim(k,(x-.461,y,z),.259,.434,.089,12,'iron','cut')
    axle(k,-1.278,y,z,4.016,.2,'iron',10)
    # A splayed outer bearing and the grounded inboard post take the shaft load.
    for u in (-3.12,-1.774):
        for s in (-1,1):
            k.beam((u,y+.967*s,.299),(u,y+.094*s,z),.183,.189,'tar')
            k.box((u,y+.913*s,.452),(.295,.39,.324),'stone')
        k.box((u,y,2.097),(.269,1.025,.171),'oak')
        k.box((u,y,z),(.293,.591,.396),'cut')
    axle(k,-3.277,y,z,.219,.331,'gold',10)
    axle(k,-3.381,y,z,.095,.196,'iron')
    k.box((.513,y,1.378),(.268,.346,1.868),'tar')
    k.box((.513,y,2.298),(.331,.563,.399),'cut')
    axle(k,.715,y,z,.124,.239,'iron')
    # Paired steel cams bear down on the heel of the tilt beam.
    for u in (-.127,.127):
        axle(k,u,y,z,.191,.392,'tar',10)
        for j in range(3):
            _blade(k,(u,y,z),tau*j/3-pi*.46,[(.266,-.121),(.528,-.091),
                   (.562,.047),(.296,.174)],.154,'iron')


def hammer(k):
    for s in (-1,1):
        x=.486*s
        k.box((x,-.921,.667),(.491,1.323,.41),'sill')
        for t in (-1,1):
            k.beam((x,-.932+t*.611,.842),(x,-.863+t*.046,2.518),.188+.004*t,.205,'tar')
        k.box((x,-.859,2.353),(.287,.833,.199),'oak')
        k.box((x,-.859,2.618),(.304,.509,.391),'cut')
        axle(k,s*.646,-.859,2.586,.24,.219,'iron',10)
        axle(k,s*.777,-.859,2.586,.073,.107,'gold')
    # Jaws of the tall head follow the arc about the trunnion. The face lands
    # flat across the yellow-hot bloom at the bottom of its swing.
    def arm(u,x=0.,v=0.):
        return x,-.859-.884*u+.468*v,2.586+.468*u+.884*v
    k.beam(arm(-1.504),arm(2.229),.384,.392,'oak',True)
    for u in (-1.123,-.355,.369,1.148):
        k.beam(arm(u-.086),arm(u+.086),.443,.441,'iron')
    axle(k,0.,-.859,2.586,1.343,.161,'iron')
    def block(u0,u1,half,base,cap,mat):
        # y runs backwards in the frame.
        points=[arm(a,b,base) for a,b in ((u1,-half),(u1,half),(u0,half),(u0,-half))]
        k.extrude(points,(0.,.468*(cap-base),.884*(cap-base)),mat)
    block(1.369,2.109,.413,-.647,.279,'iron')
    block(1.343,2.141,.457,-.298,-.113,'cut')
    block(1.391,2.106,.433,-.819,-.593,'slate')
    block(1.408,2.052,.388,.279,.388,'smoke')
    for s in (-1,1):
        axle(k,*arm(1.704,s*.466,-.194),.057,.064,'gold',6)
    # Anvil, short heel and long drawn horn; the blank projects to the operator.
    courses(k,oblong(0.,-2.342,.522,.453,.133),
            [(.458,.141,None),(.616,.141,'stone'),(.886,.028,'sill'),(.991,.041,'quarry'),
             (1.034,.026,'tar'),(1.116,.025,'iron'),(1.278,-.162,'iron'),
             (1.511,-.112,'iron'),(1.586,.022,'smoke')],top=True)
    k.extrude([(-1.067,-2.107,1.523),(-.391,-2.107,1.244),(.794,-2.107,1.42),
               (.821,-2.107,1.58),(-1.062,-2.107,1.58)],(0.,-.471,0.),'iron')
    k.box((-.324,-2.316,1.666),(1.544,.331,.157),'spice')
    k.box((-.043,-2.316,1.671),(.621,.362,.191),'amber')
    k.box((-.87,-2.318,1.673),(.621,.211,.145),'brick')


def firebox(k):
    # Sloping shoulders below the stack. Hot throat set deeply into a stone arch.
    x,y=-.071,1.944
    ring=oblong(x,y,1.375,1.177,.279)
    courses(k,ring,[(.439,.182,None),(.781,.127,'stone'),(.951,.127,'quarry'),
                    (1.019,0.,'brick'),(2.461,0.,'brick'),(2.552,.067,'sill'),
                    (2.666,.067,'quarry'),(2.687,0.,'stone')])
    loopholes(k,ring,0.,2.687,3.491,[3,0,2,0,3,0,0,0],.249,.5,'brick','sill','spice')
    courses(k,ring,[(3.491,0.,None),(3.613,.117,'brick'),(3.732,.117,'iron'),
                    (4.174,-.384,'coal')],top=True)
    for r,base,d,m in [(.719,.808,.044,'shade'),(.532,.853,.058,'brick'),
                       (.416,.876,.066,'spice'),(.281,.918,.072,'amber')]:
        k.panel([(x-r,.767-d,base),(x+r,.767-d,base)]+
                [(x+r*cos(j*pi/8),.767-d,1.396+.819*r*sin(j*pi/8)) for j in range(9)],m)
    k.arch((x,.746,1.396),.689,.188,.427,'sill',9,.583)
    for s in (-1,1):
        k.box((x+s*.784,.735,1.097),(.209,.429,.687),'stone')
        k.box((x+s*.799,.748,1.389),(.262,.582,.128),'quarry')
        for t in (-1,1):
            k.beam((x+s*1.351,y+t*.904,.723),(x+s*1.273,y+t*.836,3.625),
                   .245,.299,'oxblood')
    k.box((x,.631,.887),(2.068,.86,.164),'iron')
    # Rear charge door on the landing above the low retaining wall.
    k.box((x,3.25,.817),(1.613,.361,.317),'sill')
    k.box((x,3.214,.581),(1.688,.398,.231),'stone')
    k.box((x,3.132,1.431),(1.091,.059,1.036),'shade')
    for s in (-1,1):
        k.box((x+s*.536,3.188,1.425),(.202,.213,1.113),'stone')
        k.box((x+s*.201,3.182,1.435),(.376,.077,.908),'iron')
    k.box((x,3.19,1.977),(1.383,.235,.137),'quarry')
    for h in (1.209,1.702):
        k.box((x,3.234,h),(.866,.046,.094),'oak')
    # Octagonal blast tower. The flared mouth and interior glow stay open to sky.
    shaft=roundel(x,y,10)
    courses(k,shaft,[(3.761,1.142,None),(4.225,1.142,'brick'),(4.336,1.187,'iron'),
                     (4.414,1.164,'sill'),(4.855,.984,'brick'),(4.921,1.032,'iron'),
                     (5.046,1.032,'iron'),(5.102,.968,'brick'),(6.339,.78,'brick'),
                     (6.416,.842,'iron'),(6.529,.842,'iron'),(6.671,.98,'brick'),
                     (6.814,.98,'oxblood'),(6.908,1.04,'sill'),(7.049,1.04,'quarry'),
                     (7.049,.771,'stone'),(6.726,.703,'shade'),(6.39,.671,'spice')],top=True)
    for a,b in zip(shaft(.988,5.014),shaft(.805,6.482)):
        k.beam(a,b,.077,.086,'iron')
    ensign(k,'ironforge_guild',(x,.631,3.571),.849,1.128)
    ensign(k,'ironforge_guild',(x,3.258,3.55),.812,1.38,(-1.,0.))


def smithy(k):
    ring=oblong(2.038,1.789,1.033,1.287,.132)
    courses(k,ring,[(.42,.117,None),(.766,.067,'stone'),(.842,.081,'quarry'),
                    (.898,0.,'sill'),(1.529,0.,'brick')])
    loopholes(k,ring,0.,1.529,2.434,[0,0,4,0,3,0,0,0],.318,.656,'brick','sill')
    courses(k,ring,[(2.434,0.,None),(2.542,.086,'brick'),(2.654,.068,'iron')],top=True)
    k.roof((2.038,1.789,2.654),2.465,3.055,.778,'coal','tar',.544,axis='y')
    for s in (-1,1):
        k.box((3.084,1.789+s*1.082,1.651),(.151,.167,1.882),'oxblood')
    start=len(k.verts)
    k.door(0.,-.026,.482,.814,.965)
    turn(k,start,2.062,3.071,pi)
    k.box((2.065,3.25,.324),(1.07,.355,.319),'stone')
    ensign(k,'ironforge_guild',(3.178,1.82,2.446),.866,1.022,(0.,1.))


def headgear(k,x,y):
    def foot(s,t,z):
        return x+s*(1.031-.065*z),y+t*(1.106-.073*z),z
    for s in (-1,1):
        for t in (-1,1):
            u,v,_=foot(s,t,.933)
            k.box((u,v,.694),(.537,.537,.498),'brick')
            k.box((u,v,1.019),(.595,.597,.177),'quarry')
            k.beam(foot(s,t,1.044),foot(s,t,6.882),.253,.255,'tar')
            for z in (1.161,3.055,4.907,6.434):
                k.box(foot(s,t,z),(.324,.315,.144),'iron')
    for z in (1.294,3.029,4.899,6.448):
        for s in (-1,1):
            k.beam(foot(s,-1,z),foot(s,1,z),.174,.174,'oak')
            if z>1.3:
                k.beam(foot(-1,s,z+.059),foot(1,s,z+.059),.143,.209,'cut')
    for s in (-1,1):
        for a,b in ((1.324,2.938),(3.068,4.876),(5.013,6.438)):
            k.beam(foot(s,-1,a),foot(s,1,b),.132,.139,'oak')
            k.beam(foot(s,1,a),foot(s,-1,b),.136,.143,'oak')
        k.beam(foot(s,1,1.361),foot(-s,1,3.028),.112,.14,'oak')
        k.beam(foot(s,-1,4.966),foot(-s,-1,6.483),.113,.143,'oak')
        ensign(k,'ironforge_guild',(x+s*.931,y,4.876),.884,1.434,(0.,s))
    # Horses at the cap carry the axle and its flanking thrust blocks.
    for s in (-1,1):
        k.box((x,y+s*.665,6.576),(1.682,.279,.336),'oak')
        k.box((x,y+s*.669,6.728),(.569,.361,.421),'iron')
        k.beam((x+s*.683,y-.649,5.482),(x+s*.021,y-.653,6.628),.149,.159,'tar')
    # Built on an east-west jig, assembled with the winding shaft facing south.
    start=len(k.verts)
    z=6.553
    axle(k,-.174,0.,z,2.294,.187,'iron',10)
    axle(k,-1.04,0.,z,.314,.324,'cut',10)
    axle(k,-1.226,0.,z,.144,.18,'gold',8)
    axle(k,.044,0.,z,.869,.308,'tar',10)
    _rim(k,(-.992,0.,z),.877,1.194,.237,20,'cut','iron',(1.096,'gold'))
    for j in range(12):
        _blade(k,(-.991,0.,z),tau*j/12,[(1.116,-.102),(1.374,-.087),
              (1.374,.087),(1.116,.102)],.219,'slate')
    for j in range(6):
        _blade(k,(-.994,0.,z),tau*j/6,[(.245,-.129),(.949,-.081),
              (.949,.081),(.245,.129)],.205,'oak')
    turn(k,start,x,y,pi*.5)
    # Reeved hoist over the charging floor; carry the ore high enough to see daylight.
    for s in (-1,1):
        k.beam((x+s*.305,y,6.557),(x+s*.311,y,3.996),.062,.059,'cut')
        k.beam((x+s*.308,y,4.024),(x+s*.449,y,3.588),.067,.055,'iron')
    courses(k,oblong(x,y,.49,.481,.092),[(2.943,-.128,'iron'),(3.086,-.098,'iron'),
           (3.461,.006,'oak'),(3.59,.034,'iron')],top=True,bottom=True)
    for s in (-1,1):
        k.drum((x+s*.21,y-.081,3.56),.246,.136,.217 if s<0 else .138,6,'slate')


def forge(k):
    bed(k)
    sluice(k)
    wheel(k)
    hammer(k)
    firebox(k)
    smithy(k)
    headgear(k,1.913,-.998)
